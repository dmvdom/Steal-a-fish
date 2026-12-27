# The Lost Dimension guardians, part 4 (family "LostStars"), as box-mobs (see boxlib.py): aliens, robots,
# spaceships and living planets. Eleven bodies, eleven clip sets:
#   Starship Graveyard: Saucer Squid, Gloop Lurker, Cosmonaut Crab, Laser Barracuda, Astro Axolotl
#   Galaxy's Edge:      Planet Whale, Comet Marlin, Constellation Shark, Galaxy Jellyfish, Cosmic Mantis, Star Eater (boss)
# Tricks used here:
#   - flat pieces are drawn as polygons straight in creature space (flat()), skins are painted by position (skin())
#   - clips can only turn boxes, so light that must "switch on" (tractor beam, laser, flames, flashes) waits folded
#     up inside the body and swings out in a frame or two
#   - things that spin look the same after a sixth or a quarter turn and only turn that far, over and over (turn()).
#     Those clips last a number of frames that 2 and 3 don't divide, so boxlib keeps every frame of them
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxlib
from boxlib import *  # noqa: F401,F403
from mobs_shells import both, edge_light, line  # (importing it also removes doubled eyelids of one-eyed faces)
from mobs_cephalopods import chain, tremble, after_eyes
from mobs_deep import separate

PI = math.pi
BLACK = (14, 12, 24)


# ================================================================ a lighter mesh for the cut-outs (as in mobs_lost_c.py)
_box_mesh = boxlib.box_mesh


def box_mesh(name, b, rects, side):
    """boxlib's cut-out boxes draw every pixel row and every edge pixel on its own; this one joins them into the
    biggest rectangles (same look, less than half the triangles), so a guardian can carry far more detail"""
    if not b.mask:
        return _box_mesh(name, b, rects, side)
    W, H = len(b.mask[0]), len(b.mask)
    on = lambda i, j: 0 <= i < W and 0 <= j < H and b.mask[j][i] != "."
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")

    def quad(pts, uvs, normal):
        vs = [bm.verts.new(R2B(*p)) for p in pts]
        n = (vs[1].co - vs[0].co).cross(vs[2].co - vs[0].co)
        if n.dot(R2B(*normal)) < 0:
            vs, uvs = vs[::-1], uvs[::-1]
        if b.glow or b.glass:  # one colour, one pixel (see paint_mob)
            x, y = rects[(b.name, fa)][:2]
            uvs = [(x + 0.3 + 0.4 * (k in (1, 2)), y + 0.3 + 0.4 * (k > 1)) for k in range(len(uvs))]
        for loop, (x, y) in zip(bm.faces.new(vs).loops, uvs):
            loop[uvl].uv = (x / side, 1 - y / side)

    fa, fb = b.mask_faces()
    # the two flat sides: runs of pixels, joined with equal runs in the rows below
    done, flat = set(), []
    for j in range(H):
        i = 0
        while i < W:
            if not on(i, j) or (i, j) in done:
                i += 1
                continue
            k = i
            while on(k, j) and (k, j) not in done:
                k += 1
            q = j + 1
            while q < H and all(on(a, q) for a in range(i, k)) and not on(i - 1, q) and not on(k, q):
                q += 1
            done |= {(a, r) for a in range(i, k) for r in range(j, q)}
            flat.append((i, j, k, q))
            i = k
    e = 0.02
    for f in (fa, fb):
        x, y, _, _ = rects[(b.name, f)]
        for i, j, k, q in flat:
            cs = ((i, j), (k, j), (k, q), (i, q))
            quad([boxlib.face_point(b, f, a / W, r / H) for a, r in cs],
                 [(x + min(max(a, i + e), k - e), y + min(max(r, j + e), q - e)) for a, r in cs], boxlib.NORMAL[f])
    # the rim: straight stretches become one strip that still shows every pixel's own colour
    x, y, _, _ = rects[(b.name, fa)]
    P0 = Vector(boxlib.face_point(b, fa, 0, 0))
    du, dv = Vector(boxlib.face_point(b, fa, 1, 0)) - P0, Vector(boxlib.face_point(b, fa, 0, 1)) - P0

    def strip(p, q, uv0, uv1, normal):
        pts = [boxlib.face_point(b, f, a / W, r / H) for f, (a, r) in ((fa, p), (fa, q), (fb, q), (fb, p))]
        quad(pts, [uv0, uv1, uv1, (uv0[0] + 0.01, uv0[1] + 0.01)], tuple(normal))

    for di, normal in ((-1, -du), (1, du)):
        for i in range(W):
            j = 0
            while j < H:
                if on(i, j) and not on(i + di, j):
                    q = j
                    while on(i, q) and not on(i + di, q):
                        q += 1
                    a = i + (di > 0)
                    strip((a, j), (a, q), (x + i + 0.5, y + j + 0.05), (x + i + 0.5, y + q - 0.05), normal)
                    j = q
                else:
                    j += 1
    for dj, normal in ((-1, -dv), (1, dv)):
        for j in range(H):
            i = 0
            while i < W:
                if on(i, j) and not on(i, j + dj):
                    k = i
                    while on(k, j) and not on(k, j + dj):
                        k += 1
                    r = j + (dj > 0)
                    strip((i, r), (k, r), (x + i + 0.05, y + j + 0.5), (x + k - 0.05, y + j + 0.5), normal)
                    i = k
                else:
                    i += 1
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


boxlib.box_mesh = box_mesh


# ================================================================ a smaller skin
_paint_mob = boxlib.paint_mob


def paint_mob(mob):
    """one-coloured boxes (light, glass) need just one pixel of the skin, and cut-outs named in P["_twin"] use one
    picture for both sides: that leaves room for the big painted boxes of a boss"""
    twins = mob.P.get("_twin", ())
    small, boxes, dots = copy.copy(mob), [], {}
    for b in mob.boxes:
        col = b.glow or (b.glass and b.glass[:3])
        if col:
            dots.setdefault(tuple(col), []).append(b)
        elif b.mask and b.name.startswith(twins):
            q = copy.copy(b)
            q.mask_faces = lambda b=b: b.mask_faces()[:1]
            boxes.append(q)
        else:
            boxes.append(b)
    for k, col in enumerate(dots):
        boxes.append(Box(f"_dot{k}", (0, 0, 0), (0, 0, 0), (0.4, 0.4, 0.4), glow=col))
    small.boxes = boxes
    grid, rects, side = _paint_mob(small)
    for k, same in enumerate(dots.values()):
        for b in same:
            rects.update({(b.name, f): rects[(f"_dot{k}", "top")] for f in FACES})
    for b in mob.boxes:
        if b.mask and b.name.startswith(twins) and (b.name, b.mask_faces()[1]) not in rects:
            rects[(b.name, b.mask_faces()[1])] = rects[(b.name, b.mask_faces()[0])]
    return grid, rects, side


boxlib.paint_mob = paint_mob


# ================================================================ drawing flat pieces
def inside(q, u, v):
    """is (u, v) in this polygon (or in this shape, if it is a function)?"""
    if callable(q):
        return q(u, v)
    hit, n = False, len(q)
    for k in range(n):
        (x0, y0), (x1, y1) = q[k], q[(k + 1) % n]
        if (y0 > v) != (y1 > v) and u < (x1 - x0) * (v - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def ball(cu, cv, r, hole=0.0):
    f = lambda u, v: hole <= math.hypot(u - cu, v - cv) <= r
    f.box = (cu - r, cu + r, cv - r, cv + r)
    return f


def blob(cu, cv, w, h, n=3.0):
    """a rounded square (n = 2: an ellipse, more = squarer), w x h across"""
    f = lambda u, v: abs((u - cu) / (w / 2)) ** n + abs((v - cv) / (h / 2)) ** n <= 1
    f.box = (cu - w / 2, cu + w / 2, cv - h / 2, cv + h / 2)
    return f


def rect(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def stroke(pts, w0, w1=None):
    """a brush line through points, w0 wide at the start and w1 at the end"""
    w1 = w0 if w1 is None else w1
    ln = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    total = sum(ln)

    def f(u, v):
        run = 0.0
        for (a, b), l in zip(zip(pts, pts[1:]), ln):
            k = max(0.0, min(1.0, ((u - a[0]) * (b[0] - a[0]) + (v - a[1]) * (b[1] - a[1])) / (l * l)))
            if math.hypot(u - a[0] - k * (b[0] - a[0]), v - a[1] - k * (b[1] - a[1])) <= (w0 + (w1 - w0) * (run + k * l) / total) / 2:
                return True
            run += l
        return False
    f.box = (min(p[0] for p in pts) - w0, max(p[0] for p in pts) + w0, min(p[1] for p in pts) - w0, max(p[1] for p in pts) + w0)
    return f


def spiral(cu, cv, r, arms=4, curl=2.6, fat=0.5, hole=0.0, phase=0.0):
    """a pinwheel galaxy: the arms get thinner towards the rim"""
    def f(u, v):
        x, y = u - cu, v - cv
        d = math.hypot(x, y)
        if d > r or d < hole:
            return False
        a = (math.atan2(y, x) / TAU * arms + curl * (d / r) ** 0.8 * arms / 4 + phase) % 1.0
        return a < fat * (1.12 - d / r) + 0.10
    f.box = (cu - r, cu + r, cv - r, cv + r)
    return f


def flat(name, plane, k, shapes, joint, thick, parent=None, cut=(), step=1, **kw):
    """A flat piece from shapes in creature space: "side" points are (z, y), "top" (x, z), "front" (x, y);
    k = where it sits on the thin axis. cut = shapes taken away again. step = 2: a bolder outline (steps of two
    pixels, half the triangles) for the big fins of a boss."""
    lo, hi = [9e9, 9e9], [-9e9, -9e9]
    for q in shapes:
        for p in [(q.box[0], q.box[2]), (q.box[1], q.box[3])] if callable(q) else q:
            for a in (0, 1):
                lo[a], hi[a] = min(lo[a], p[a]), max(hi[a], p[a])
    on = set()
    for i in range(math.floor(lo[0] * PX) - step, math.ceil(hi[0] * PX) + step):
        for j in range(math.floor(lo[1] * PX) - step, math.ceil(hi[1] * PX) + step):
            u, v = (i // step + 0.5) * step / PX, (j // step + 0.5) * step / PX
            if any(inside(q, u, v) for q in shapes) and not any(inside(q, u, v) for q in cut):
                on.add((i, j))
    assert on, f"{name}: nothing drawn"
    a0, a1 = min(p[0] for p in on), max(p[0] for p in on) + 1
    b0, b1 = min(p[1] for p in on), max(p[1] for p in on) + 1
    rows = range(b0, b1) if plane == "top" else range(b1 - 1, b0 - 1, -1)
    mask = ["".join("#" if (i, j) in on else "." for i in range(a0, a1)) for j in rows]
    u, v = (a0 + a1) / 2 / PX, (b0 + b1) / 2 / PX
    at = {"side": (k, v, u), "top": (u, k, v), "front": (u, v, k)}[plane]
    return Box(name, joint, at, parent=parent, mask=mask, plane=plane, thick=thick, **kw)


def cube(name, at, size, parent=None, joint=None, **kw):
    return Box(name, joint or at, at, size, parent, **kw)


THIN = {"side": 0, "top": 1, "front": 2}


def mirror(b, parent=None):
    """the -X twin of a +X box called ...R"""
    m = flip(b.mask) if b.mask and b.plane != "side" else b.mask
    x = lambda p: (-p[0], p[1], p[2])
    par = parent or (b.parent[:-1] + "L" if b.parent and b.parent.endswith("R") else b.parent)
    return Box(b.name[:-1] + "L", x(b.joint), x(b.at), None if m else b.size, par, m, b.plane, b.size[THIN[b.plane]] if m else 0.5, b.glow, b.glass, b.light)


def two(*boxes):
    """both sides of these +X boxes, parents first"""
    return [q for b in boxes for q in (mirror(b), b)]


# ================================================================ painting by position
def rnd3(i, j, k, seed=0):
    n = (i * 374761393 + j * 668265263 + k * 2147483647 + seed * 144269) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 0x1000000


def noise(x, y, z, cell=2.0, seed=0):
    """smooth 3D noise 0..1"""
    x, y, z = x / cell, y / cell, z / cell
    i, j, k = math.floor(x), math.floor(y), math.floor(z)
    a, b, c = (smooth(v) for v in (x - i, y - j, z - k))
    v = 0.0
    for di in (0, 1):
        for dj in (0, 1):
            for dk in (0, 1):
                v += rnd3(i + di, j + dj, k + dk, seed) * (a if di else 1 - a) * (b if dj else 1 - b) * (c if dk else 1 - c)
    return v


def place(b, face, i, j, w, h):
    """creature-space position (at rest) of the middle of a pixel"""
    o = face_point(b, face, (i + 0.5) / w, (j + 0.5) / h)
    return b.joint[0] + o[0], b.joint[1] + o[1], b.joint[2] + o[2]


def on(b, i, j):
    return 0 <= j < len(b.mask) and 0 <= i < len(b.mask[0]) and b.mask[j][i] != "."


def skin(c, b, fn):
    """fn(x, y, z, i, j) -> a colour, (colour, True) to keep it unshaded, or None to leave the pixel"""
    for j in range(c.h):
        for i in range(c.w):
            if b.mask and not on(b, i, j):
                continue
            r = fn(*place(b, c.face, i, j, c.w, c.h), i, j)
            if r is not None:
                c.put(i, j, r[0] if isinstance(r[0], tuple) else r, isinstance(r[0], tuple))


def rim(c, b, col, bright=False, width=1, col2=None):
    """colours the outermost pixels of a cut-out (col2 = the pixels just inside them)"""
    todo = []
    for j in range(c.h):
        for i in range(c.w):
            if on(b, i, j):
                d = next((q for q in range(1, width + 2) if any(not on(b, i + p * q, j + r * q) for p, r in ((1, 0), (-1, 0), (0, 1), (0, -1)))), 9)
                if d <= width:
                    todo.append((i, j, col, bright))
                elif d == width + 1 and col2:
                    todo.append((i, j, col2, False))
    for q in todo:
        c.put(*q)


def ramp(stops, k):
    """a colour from a list of stops, k = 0..1, in flat steps"""
    k = max(0.0, min(0.9999, k)) * (len(stops) - 1)
    a = int(k)
    return mix(stops[a], stops[a + 1], k - a)


def dith(i, j, n=0.5):
    return ((i + j) % 2 - 0.5) * n


CHROME = [(250, 253, 255), (206, 222, 244), (150, 176, 214), (232, 242, 252), (96, 108, 146), (62, 66, 100), (120, 124, 164), (176, 178, 206)]


def chrome(c, tint=None, k=0.0, stops=CHROME):
    """polished metal: sky on top, a dark horizon, the floor mirrored below"""
    for j in range(c.h):
        for i in range(c.w):
            if c.face == "top":
                q = mix(stops[0], stops[1], abs((i + 0.5) / c.w - 0.5) * 2)
            elif c.face == "bottom":
                q = stops[-3]
            else:
                q = stops[min(len(stops) - 1, int((j + 0.5) / c.h * len(stops)))]
            c.put(i, j, mix(q, tint, k) if tint else q)


def plate(c, hi, lo):
    """a raised plate: lit top and front edge, dark lower and back edge"""
    c.col(-1, lo)
    c.row(-1, lo)
    c.col(0, hi)
    c.row(0, hi)


def glint(c, i, j, col=(255, 255, 255), n=3):
    """a comic-book highlight: a short bright slash and a dot"""
    for k in range(n):
        c.put(i + k, j, col, True)
    c.put(i, j + 1, col, True)
    c.put(i + n + 1, j, col, True)


def lit(c, col):
    c.fill(col)
    c.bright = {(i, j) for i in range(c.w) for j in range(c.h)}


def pal(top, back, belly, hi, **kw):
    return {"top": top, "back": back, "belly": belly, "hi": hi, "lid": back, **kw}


# ================================================================ motion helpers
def turn(t, steps, fold=TAU / 4):
    """an endless spin for something that looks the same after `fold` radians: `steps` folds in one clip"""
    return fold * ((steps * t) % 1.0) - fold / 2


def ring(t, t0, waves, damp=4.0, size=1.0):
    """a wobble that starts at t0, dies away and is gone by the end of the clip"""
    if t <= t0:
        return 0.0
    return size * math.exp(-damp * (t - t0) / (1 - t0)) * math.sin(TAU * waves * (t - t0) / (1 - t0)) * min(1.0, (1 - t) / 0.12)


def bump(t, a, b):
    """0 .. 1 .. 0 between times a and b"""
    return math.sin(PI * (t - a) / (b - a)) ** 2 if a < t < b else 0.0


def gate(t, a, b, soft=0.03):
    """0, then 1 between a and b, then 0 again; soft = how long the switch takes"""
    return smooth((t - a) / soft + 0.5) * (1 - smooth((t - b) / soft + 0.5))


def fr(n):
    """seconds for n frames"""
    return n / FPS


def clipset(name, swim, chase, idle, sleep, attack, wake, hit, optional=()):
    return ClipSet(name, [("Swim", "cycle", *swim), ("Chase", "cycle", *chase), ("Idle", "cycle", *idle), ("Sleep", "cycle", *sleep),
                          ("Attack", "once", *attack), ("Wake", "once", *wake)], {"Attack": hit}, optional)


def wrap(box, i, j, w, h, fw=None, look=1, **k):
    """an eye that goes round the front corner of its box: looks ahead and to the side"""
    fw = fw or w
    return [Eye(box, i, j, w, h, "side", pupil_at=(0, look), **k), Eye(box, 0, j, fw, h, "front", pupil_at=(fw - max(1, fw // 2), look), **k)]


MOBS, WATER = [], {}
GRAVEYARD, EDGE = (44, 30, 96), (18, 8, 54)  # the water of the two zones, for the previews


def guardian(species, boxes, P, paint, clips, studs, eyes, water):
    m = Mob(species, species.replace(" ", ""), boxes, P, paint, clips, studs, eyes)
    P["_b"] = {b.name: b for b in boxes}
    WATER[m.template] = water
    separate(m)
    MOBS.append(m)


LIME, MAGENTA, CYAN = (120, 255, 50), (255, 50, 190), (40, 210, 255)


# ================================================================ SAUCER SQUID: an alien flies its own head
def limb(name, start, segs, parent, ov=0.4):
    """a hanging +X limb: boxes <name>1R, 2R, ... segs = (width, length)"""
    out, y = [], start[1]
    for k, (w, l) in enumerate(segs):
        out.append(Box(f"{name}{k + 1}R", (start[0], y - (ov / 2 if k else 0), start[2]), (start[0], y - l / 2, start[2]), (w, l, w), parent))
        parent, y = f"{name}{k + 1}R", y - l + ov
    return out


BEAM = [rect(-1.65, 1.65, -2.4, -1.1), rect(-2.65, 2.65, 0.0, 1.7), rect(-3.65, 3.65, 3.0, 5.0)]


def saucer_squid():
    b = [
        flat("Hull", "top", 12.0, [ball(0, 0, 9.2)], (0, 12.0, 0), 1.33),
        flat("Under", "top", 10.75, [ball(0, 0, 6.35)], (0, 11.3, 0), 1.33, "Hull"),
        flat("Emitter", "top", 10.05, [ball(0, 0, 2.7)], (0, 10.6, 0), 0.5, "Under", glow=LIME, light=18),
        flat("Deck", "top", 13.1, [ball(0, 0, 6.05)], (0, 12.6, 0), 1.0, "Hull"),
        flat("Dome1", "top", 15.1, [ball(0, 0, 4.7)], (0, 13.5, 0), 3.0, "Deck", glass=(140, 235, 255, 0.84)),
        flat("Dome2", "top", 17.35, [ball(0, 0, 4.0)], (0, 16.6, 0), 1.5, "Dome1", glass=(140, 235, 255, 0.84)),
        flat("Dome3", "top", 18.5, [ball(0, 0, 2.7)], (0, 18.1, 0), 0.8, "Dome2", glass=(170, 240, 255, 0.74)),
        cube("Alien", (0, 15.75, -0.2), (6.0, 4.67, 4.33), "Deck", (0, 13.6, 0.4)),
        flat("Antenna", "side", 0, [stroke([(0.2, 18.6), (0.5, 20.2), (0.0, 21.4)], 0.6)], (0, 18.8, 0.2), 0.5, "Dome3"),
        cube("Blip", (0, 21.9, 0), (1.33, 1.33, 1.33), "Antenna", (0, 21.4, 0), glow=MAGENTA, light=8),
    ]
    for n, col, off in (("LightsA", MAGENTA, 0.0), ("LightsB", (255, 200, 30), TAU / 12)):
        b.append(flat(n, "top", 12.0, [ball(9.25 * math.cos(off + TAU * k / 6), 9.25 * math.sin(off + TAU * k / 6), 0.72) for k in range(6)], (0, 12.0, 0), 0.9, "Hull", glow=col))
    turnq = {"F": lambda p: p, "B": lambda p: (-p[0], -p[1]), "R": lambda p: (-p[1], p[0]), "L": lambda p: (p[1], -p[0])}
    for k, (q, f) in enumerate(turnq.items()):  # the tractor beam: four fans of light, folded flat in the hull
        hx, hz = f((0, -2.9))
        b.append(flat("Beam" + q, "top", 11.0 + 0.3 * k, [[f(p) for p in r] for r in BEAM], (hx, 11.0 + 0.3 * k, hz), 0.27, "Under", glow=(110, 255, 40)))
    for n, x, z in (("TF", 2.6, -3.6), ("TM", 4.7, 0.2), ("TB", 2.6, 3.9)):
        b += two(*limb(n, (x, 10.6, z), ((1.67, 3.67), (1.33, 3.67), (1.0, 3.33)), "Under"))
    return b


GREY = [  # a big slanted alien eye
    "####...",
    "#ww###.",
    "#ww####",
    "#######",
    ".######",
    "..#####",
    "...###.",
]


def paint_saucer(c, box, P):
    b = P["_b"][box]
    hi, base, dark, line_ = P["hi"], P["top"], P["back"], P["seam"]
    if box in ("Hull", "Deck", "Under"):
        rmax = {"Hull": 9.2, "Deck": 6.05, "Under": 6.35}[box]

        def metal(x, y, z, i, j):
            r, a = math.hypot(x, z), math.atan2(z, x)
            sector = (a / TAU * 12 + 0.5) % 1.0
            shine = 0.5 + 0.5 * math.cos(2 * (a - 2.2))  # brushed metal catches the light in two fans
            if box == "Under":
                if r > rmax - 0.5:
                    return line_
                return P["belly"] if 3.6 < r < 5.6 and abs((a / TAU * 6) % 1 - 0.5) < 0.22 else mix(dark, line_, 0.45)
            if c.face == "bottom":
                if box == "Hull" and 7.3 < r < 8.5 and abs((a / TAU * 12) % 1 - 0.5) < 0.2:
                    return P["lamp"], True
                return mix(dark, line_, 0.3)
            if box == "Hull" and r > 8.75:
                return line_
            if r > rmax - (0.45 if box == "Deck" else 0.85):
                return hi
            if box == "Hull":
                if 7.0 < r < 7.55:
                    return P["trim"]
                if r > 7.55:
                    return mix(base, hi, 0.55 * shine)
            elif r > rmax - 1.1:
                return P["trim2"]
            if abs(sector - 0.5) < 0.12 / max(r, 1) * 3.2:
                return line_
            return mix(mix(base, dark, 0.25), hi, 0.75 * shine)
        skin(c, b, metal)
    elif box == "Alien":
        g, g2, g3 = P["alien"], P["alien2"], P["alien3"]
        c.fill(g)
        if c.face == "top":
            for i, j in ((4, 4), (5, 4), (4, 5), (11, 7), (10, 7), (8, 2), (12, 3), (2, 8)):
                c.put(i, j, g2)
        elif c.side or c.face == "back":
            c.rect(0, c.h - 3, c.w, 3, g2)
            for i, j in ((5, 3), (6, 3), (8, 6), (3, 7)):
                c.put(i, j, g2)
            if c.side:
                c.rect(4, 5, 2, 3, g2)
                c.put(4, 6, mul(g2, 0.6))
        elif c.face == "front":
            c.row(0, g3)
            c.row(1, mix(g, g3, 0.5))
            c.rect(5, 11, 8, 2, P["mouth"])  # a grin that is up to something
            c.rect(3, 10, 2, 2, P["mouth"])
            c.rect(13, 10, 2, 2, P["mouth"])
            c.rect(2, 9, 1, 1, P["mouth"])
            c.rect(15, 9, 1, 1, P["mouth"])
            c.rect(6, 12, 6, 1, P["tongue"], True)
            for i in (5, 10):
                c.rect(i, 11, 2, 1, (255, 255, 255), True)

            def eyes():
                for m in (False, True):
                    x0 = c.w - 8 if m else 1
                    c.rect(x0, 2, 7, 7, g)
                    for q, r in enumerate(GREY):
                        for p, ch in enumerate(r[::-1] if m else r):
                            if ch != ".":
                                c.put(x0 + p, 2 + q, (16, 6, 36) if ch == "#" else (255, 255, 255), True)
                    for p, q in ((4, 5), (5, 5), (5, 4), (3, 5)):
                        c.put(x0 + (6 - p if m else p), 2 + q, (130, 80, 230), True)
            after_eyes(c, eyes)
    elif box == "Antenna":
        c.fill(P["belly"])
        c.stripes(dark, 3, 1, vertical=False)
    elif box[0] == "T":  # tentacles: violet above, a row of pale suckers inside
        n = int(box[2])
        limbtop = P["arm"]

        def flesh(x, y, z, i, j):
            k = (10.6 - y) / 9.6
            col = ramp([P["arm3"], limbtop, limbtop, P["arm2"]], k)
            if noise(x, y, z, 1.1, 5) > 0.68:
                col = mix(col, P["arm3"], 0.6)
            return col
        skin(c, b, flesh)
        inner = {"F": "back", "B": "front", "M": "left" if box.endswith("R") else "right"}[box[1]]
        if c.face == inner:
            c.fill(P["under"])
            for j in range(1, c.h, 3):
                c.rect(1, j, max(1, c.w - 2), 1, P["suck"], True)
        elif c.face not in ("top", "bottom"):
            c.col(0, mix(c.get(0, c.h // 2), P["under"], 0.45))
        if n == 3 and c.face == "bottom":
            c.fill(P["suck"])


P_SAUCER = pal((168, 178, 220), (92, 92, 150), (206, 214, 240), (240, 246, 255), seam=(58, 52, 104), trim=(255, 60, 180), trim2=(60, 214, 236), lamp=(255, 236, 120),
               alien=(124, 232, 62), alien2=(74, 178, 50), alien3=(196, 255, 120), mouth=(24, 60, 40), tongue=(255, 96, 150), cheek=(96, 206, 90),
               arm=(196, 52, 176), arm2=(255, 128, 196), arm3=(110, 34, 146), under=(244, 150, 214), suck=(255, 232, 246), lid=(94, 200, 54))

SQ_ARMS = (("TF", 0.55, -0.85, 0.0), ("TM", 1.0, 0.0, 1.9), ("TB", 0.55, 0.85, 3.8))


def sq_arms(t, spread=0.45, bend=-0.35, tip=-0.35, amp=0.25, f=1, trail=0.0, squeeze=0.0):
    """six arms: spread / bend / tip = how far each part leans outwards, amp = the wave running down them, trail = dragged behind"""
    out = {}
    for n, ox, oz, ph in SQ_ARMS:
        for q, sg in (("L", -1), ("R", 1)):
            p2 = ph + (0.7 if sg > 0 else 0)
            for k, a in enumerate((spread, bend, tip)):
                a += amp * (0.5, 0.9, 1.4)[k] * s(f * t, p2 - 1.0 * k) + squeeze * (0.6, 1.0, 1.2)[k] * s(f * t, -0.8 * k)
                out[f"{n}{k + 1}{q}"] = (-oz * a - trail * (0.55, 0.35, 0.3)[k], 0, sg * ox * a)
    return out


def sq_beam(k, wob=0.0):
    a = 1.98 * k
    return {"BeamF": (a + wob, 0, 0), "BeamB": (-a - wob, 0, 0), "BeamR": (0, 0, a + wob), "BeamL": (0, 0, -a - wob)}


def sq_lights(t, steps):
    a = turn(t, steps, TAU / 6)
    return {"LightsA": (0, a, 0), "LightsB": (0, a, 0)}


def sq_swim(t):  # hovers along like a proper flying saucer, wobbling round its middle
    pose = add(sq_arms(t, 0.42, -0.30, -0.35, 0.16, 1, 0.55, 0.20), sq_lights(t, 6), {
        "Alien": (0.06 * s(t, 1.0), 0.16 * s(t, 0.4), 0.05 * s(t)), "Antenna": (0.16 * s(t, 2.4), 0, 0.12 * s(t, 1.0))})
    return pose, (0.25 * s(t, 0.6), 0.55 * s(t, -0.4), 0, -0.13 + 0.05 * s(t, 1.2), 0, 0.09 * s(t, 2.7))


def sq_chase(t):
    pose = add(sq_arms(t, 0.10, -0.10, -0.10, 0.30, 2, 1.55, 0.26), sq_lights(t, 6), {
        "Alien": (-0.22 + 0.10 * s(2 * t, 1.0), 0.10 * s(t), 0.12 * s(t, 0.8)), "Antenna": (0.55 + 0.22 * s(2 * t, 2.4), 0, 0.2 * s(t, 1.0)), "Blip": (0.4 * s(2 * t), 0, 0)})
    return pose, (0.5 * s(t), 0.9 + 0.4 * s(2 * t), 0.3 * s(2 * t, 1.0), -0.40 + 0.06 * s(2 * t, 1.2), 0.12 * s(t, 0.5), 0.22 * s(t, 2.4))


def sq_idle(t):
    k = bump(t, 0.38, 0.86)  # spots you and waves hello
    pose = add(sq_arms(t, 0.34, -0.30, -0.30, 0.20, 1, 0, 0.12), sq_lights(t, 5), {
        "Alien": (0.05 * s(2 * t), 0.42 * s(t, -0.2) * (1 - k), 0.14 * k * s(4 * t)), "Antenna": (0.12 * s(2 * t, 1.0), 0, 0.12 * s(t)),
        "TF1R": (1.15 * k, 0, 0.75 * k), "TF2R": (0.5 * k, 0, 0.55 * k + 0.45 * k * s(6 * t)), "TF3R": (0.35 * k, 0, 0.35 * k + 0.75 * k * s(6 * t, -0.9))})
    return pose, (0, 0.40 * s(t), 0, 0.05 * s(t, 1.2) + 0.06 * k, 0, 0.06 * s(t, 2.7) - 0.07 * k)


def sq_sleep(t):  # parked askew on its own arms, the pilot nodding off at the wheel
    b = s(t)
    pose = add({}, {"Alien": (-0.24 + 0.05 * b, 0.12, 0.16 + 0.03 * b), "Antenna": (0.5 + 0.06 * b, 0, 0.5), "Blip": (0.2 * b, 0, 0), "Dome1": (0, 0, 0)}, sq_lights(0, 1))
    for n, ox, oz, ph in SQ_ARMS:
        for q, sg in (("L", -1), ("R", 1)):
            az = {"TF": 0.95, "TM": 0.0, "TB": -0.95}[n] * (1 if q == "R" else -1)  # lifted level, then turned to lie like a star
            out = 1.38 + 0.03 * b
            pose[f"{n}1{q}"] = (oz * -0.55 * 1.2, 0, sg * out) if n == "TM" else (-oz * 1.30, 0, sg * 0.62)
            pose[f"{n}2{q}"] = (0, 0, sg * 0.22) if n == "TM" else (-oz * 0.25, 0, sg * 0.05)
            pose[f"{n}3{q}"] = (0.55, 0, sg * 0.20) if n == "TM" else (-oz * 0.20, 0, -sg * 0.65 + 0.06 * s(t, ph))
    return pose, (0, -9.35 + 0.10 * b, 0, 0.03, 0, 0.075 + 0.008 * b)


def sq_attack(t):
    rest, (rp, rr) = sq_swim(0), sq_swim(0)
    dip = (add(sq_arms(0, -0.25, -0.45, -0.6, 0), {"Alien": (-0.35, 0, 0), "Antenna": (-0.5, 0, 0)}), (0, -1.6, 1.8, -0.38, 0, 0))
    rise = (add(sq_arms(0, 1.05, 0.35, 0.45, 0), {"Alien": (0.10, 0, 0), "Antenna": (0.6, 0, 0)}), (0, 4.2, -0.6, 0.62, 0, 0))
    grab = (add(sq_arms(0, 0.75, -0.75, -0.95, 0), {"Alien": (-0.25, 0, 0), "Antenna": (0.9, 0, 0), "TF1R": (0.35, 0, 0), "TF1L": (0.35, 0, 0)}), (0, 0.6, -4.6, 0.66, 0, 0))
    lift = (add(sq_arms(0, 0.35, -0.75, -1.2, 0), {"Alien": (0.05, 0, 0), "Antenna": (-0.3, 0, 0)}), (0, 3.0, -2.4, 0.40, 0, 0))
    pose, root = keys(t, (0, rest), (0.22, dip, ease_out), (0.36, rise, ease_out), (0.40, rise), (0.50, grab, ease_in), (0.60, grab), (0.74, lift), (0.80, lift), (1, rest))
    on_ = gate(t, 0.345, 0.76, 0.04)
    shake = gate(t, 0.36, 0.74, 0.05)
    pose = add(pose, sq_beam(on_, 0.09 * on_ * s(9 * t)), sq_lights(t, 6), {"Alien": (0, 0, 0.14 * shake * s(8 * t))})
    return pose, (root[0] + 0.12 * shake * s(13 * t), root[1] + 0.12 * shake * s(11 * t, 1), *root[2:])


def sq_wake(t):  # lights on, shoots up like a cork, spins its wobble off
    a, z = sq_sleep(0), sq_idle(0)
    jolt = (add(a[0], {"Alien": (0.55, -0.12, -0.16), "Antenna": (-0.9, 0, -0.6)}), (0, -8.6, 0, 0.0, 0, -0.10))
    up = (add(sq_arms(0, -0.20, -0.10, -0.10, 0), {"Alien": (0.30, 0, 0), "Antenna": (0.8, 0, 0)}), (0, 2.6, 0, 0.10, 0, 0.0))
    pose, root = keys(t, (0, a), (0.10, a), (0.18, jolt, ease_out), (0.28, jolt), (0.46, up, ease_out), (0.66, z), (1, z))
    k = ring(t, 0.40, 3.5, 3.0)
    pose = add(pose, sq_lights(t, 4), {"Alien": (0.2 * k, 0.5 * ring(t, 0.44, 2, 2.5), 0.2 * k), "Antenna": (0, 0, 0.7 * k)})
    return pose, (root[0], root[1] - 0.8 * k, root[2], root[3] + 0.16 * k, 0, root[5] + 0.22 * ring(t, 0.36, 3.0, 3.0))


guardian("Saucer Squid", saucer_squid(), P_SAUCER, paint_saucer, clipset(
    "SaucerSquidClips", (fr(65), sq_swim), (fr(29), sq_chase), (fr(91), sq_idle), (4.0, sq_sleep), (1.1, sq_attack), (1.4, sq_wake), 0.55), 22,
    [Eye("Alien", 1, 2, 7, 7, "front", white=(24, 10, 48), pupil=(24, 10, 48), shine=None)], GRAVEYARD)


# ================================================================ GLOOP LURKER: a slime that has swallowed everything lost out here
SLIME = (96, 255, 40)


def drips(u0, u1, v, *tips):
    """the ragged lower edge of a slime cap: tips = (centre, half width, how far down)"""
    f = lambda a, h: (u0 <= a <= u1 and v - 0.7 <= h <= v) or any(abs(a - m) <= w and v - d + w <= h <= v or math.hypot(a - m, h - (v - d + w)) <= w for m, w, d in tips)
    f.box = (u0, u1, v - max(t[2] for t in tips) - 1, v)
    return f


def gloop():
    b = [
        flat("Low", "top", 2.9, [blob(0, 0, 13.6, 12.4, 3.4)], (0, 0.6, 0), 4.6, glass=(*SLIME, 0.52)),
        flat("Puddle", "top", 0.33, [blob(0, 0.2, 14.6, 13.4, 2.6), ball(-6.9, -3.4, 1.8), ball(7.2, 1.6, 1.9), ball(3.0, -6.7, 1.5), ball(-5.0, 6.1, 1.7)], (0, 0.3, 0), 0.67, "Low"),
        cube("Gum", (0, 5.0, 0), (11.0, 0.8, 10.0), "Low", (0, 5.0, 3.0)),
        cube("Tongue", (0, 5.6, -1.6), (4.0, 0.67, 6.67), "Gum", (0, 5.5, 2.0)),
        flat("Up", "top", 8.6, [blob(0, 0, 12.8, 11.6, 3.2)], (0, 5.6, 4.9), 5.0, "Low", glass=(*SLIME, 0.52)),
        cube("Palate", (0, 5.95, 0), (10.6, 0.6, 9.6), "Up", (0, 5.6, 4.9)),
        flat("TeethTop", "front", -5.35, [drips(-5.0, 5.0, 6.5, (-3.9, 0.7, 2.1), (-1.5, 0.95, 2.9), (1.3, 0.7, 2.0), (3.6, 0.95, 2.6))], (0, 6.0, -5.2), 0.8, "Palate"),
        flat("TeethLow", "front", -5.0, [[(p[0], 10.2 - p[1]) for p in q] for q in ([(-3.4, 5.2), (-2.6, 5.2), (-2.75, 3.6), (-3.25, 3.6)], [(-0.5, 5.2), (0.5, 5.2), (0.25, 3.2), (-0.25, 3.2)], [(1.9, 5.2), (2.9, 5.2), (2.6, 3.7), (2.2, 3.7)])], (0, 5.2, -5.0), 0.7, "Gum"),
        flat("Cap", "top", 11.4, [blob(0, 0, 12.0, 10.8, 2.7)], (0, 11.0, 0), 1.2, "Up"),
        flat("DripF", "front", -5.95, [drips(-5.6, 5.6, 11.7, (-4.6, 0.85, 3.4), (-2.6, 0.7, 1.9), (-0.4, 1.0, 1.7), (2.2, 0.85, 3.0), (4.4, 0.75, 4.4))], (0, 11.4, -5.6), 0.7, "Up"),
        flat("DripB", "front", 5.95, [drips(-5.6, 5.6, 11.7, (-4.2, 0.9, 3.0), (-1.4, 0.8, 4.4), (1.4, 1.0, 2.2), (4.4, 0.8, 3.4))], (0, 11.4, 5.6), 0.7, "Up"),
        flat("DripL", "side", -6.55, [drips(-4.8, 4.8, 11.7, (-3.6, 0.8, 2.4), (-1.0, 1.0, 4.4), (1.6, 0.7, 2.2), (3.9, 0.8, 3.6))], (-6.2, 11.4, 0), 0.7, "Up"),
        flat("DripR", "side", 6.55, [drips(-4.8, 4.8, 11.7, (-3.9, 0.8, 4.0), (-1.6, 0.8, 1.9), (1.2, 1.0, 3.6), (3.8, 0.8, 2.2))], (6.2, 11.4, 0), 0.7, "Up"),
        cube("Helmet", (2.6, 8.7, -1.6), (4.0, 4.0, 4.0), "Up"),
        cube("Visor", (2.6, 8.7, -3.4), (3.0, 2.67, 1.0), "Helmet", (2.6, 8.7, -1.6)),
        flat("Bones", "front", -2.6, [rect(-5.0, 1.4, 2.55, 3.1), ball(-4.9, 2.85, 1.15), [(0.8, 2.8), (2.6, 4.5), (2.2, 2.8), (2.6, 1.1)]] + [rect(x, x + 0.55, 2.85 - h, 2.85 + h) for x, h in ((-3.2, 1.6), (-2.1, 1.5), (-1.0, 1.25), (0.1, 0.9))], (-1.2, 2.8, -2.6), 0.6, "Low", cut=[rect(-5.45, -4.9, 2.95, 3.45)]),
        flat("Bubbles", "front", 1.0, [ball(-3.8, 7.2, 0.75), ball(-2.5, 9.4, 0.5), ball(-4.6, 9.2, 0.35), ball(-0.8, 7.6, 0.4), ball(4.6, 6.9, 0.4)], (0, 8.2, 1.0), 0.9, "Up", glow=(190, 255, 40)),
        cube("Core", (0.5, 2.7, 1.8), (3.0, 2.67, 3.0), "Low", glow=(60, 220, 20), light=24),
        cube("StalkA1", (0, 13.1, 0.2), (1.67, 3.0, 1.67), "Cap", (0, 11.8, 0.2)),
        cube("StalkA2", (0, 15.4, 0.2), (1.33, 2.33, 1.33), "StalkA1", (0, 14.4, 0.2)),
        cube("EyeA", (0, 18.1, 0), (4.33, 4.33, 4.0), "StalkA2", (0, 16.3, 0.2)),
    ]
    b += two(cube("Stalk1R", (4.0, 12.7, -1.4), (1.33, 2.33, 1.33), "Cap", (4.0, 11.8, -1.4)),
             cube("Stalk2R", (4.0, 14.4, -1.4), (1.33, 1.67, 1.33), "Stalk1R", (4.0, 13.7, -1.4)),
             cube("EyeR", (4.0, 16.5, -1.6), (3.33, 3.33, 3.33), "Stalk2R", (4.0, 15.0, -1.4)),
             cube("Arm1R", (6.6, 4.5, -1.8), (2.0, 3.67, 2.0), "Low", (6.4, 6.0, -1.8)),
             cube("Arm2R", (6.6, 1.8, -1.8), (1.67, 3.0, 1.67), "Arm1R", (6.6, 3.0, -1.8)),
             cube("FistR", (6.6, -0.6, -1.8), (3.0, 3.0, 3.0), "Arm2R", (6.6, 0.6, -1.8)))
    return b


def paint_gloop(c, box, P):
    b = P["_b"][box]
    g, hi, dk = P["top"], P["hi"], P["back"]

    def goo(x, y, z, i, j):
        n = noise(x, y * 0.7, z, 2.2, 4)
        return hi if n > 0.72 else mix(g, hi, 0.4) if n > 0.6 else mix(g, dk, 0.45) if n < 0.3 else g
    if box in ("Gum", "Tongue", "Palate"):
        c.fill(P["gum"] if box != "Tongue" else P["tongue"])
        if box == "Tongue":
            if c.face == "top":
                c.rect(c.w // 2, 1, 1, c.h - 3, mul(P["tongue"], 0.78))
                c.rect(1, 0, c.w - 2, 2, mix(P["tongue"], (255, 255, 255), 0.35))
        else:
            for j in range(c.h):
                for i in range(c.w):
                    if (j + i // 3) % 5 == 0:
                        c.put(i, j, mul(P["gum"], 0.78))
            c.border(P["gum2"])
    elif box.startswith("Teeth"):
        skin(c, b, lambda x, y, z, i, j: P["gum2"] if box == "TeethTop" and y > 5.85 else (mix(P["tooth"], (120, 200, 60), 0.0 if (box == "TeethTop") == (y < 5.0) else 0.3), True))
    elif box == "Puddle":
        skin(c, b, goo)
        rim(c, b, dk, col2=mix(g, dk, 0.5))
    elif box == "Cap" or box.startswith("Drip"):
        skin(c, b, goo)
        if box == "Cap":
            if c.face == "top":
                for (u, v, r) in ((-3.0, -2.6, 1.5), (2.7, 2.6, 0.9), (-4.0, 2.0, 0.6)):
                    skin(c, b, lambda x, y, z, i, j: (P["shine"], True) if math.hypot(x - u, z - v) < r else None)
        else:
            edge_light(c, b, None, dk)
            for j in range(c.h):  # wet highlights down the left of every drip
                for i in range(c.w):
                    if on(b, i, j) and not on(b, i - 1, j) and on(b, i + 2, j) and 2 < j and on(b, i, j + 1):
                        c.put(i, j, P["shine"], True)
    elif box == "Helmet":
        w, w2 = P["white"], P["white2"]
        c.fill(w)
        c.border(w2)
        if c.side:
            c.rect(4, 4, 4, 4, P["red"])
            c.rect(5, 5, 2, 2, w)
        elif c.face == "top":
            c.rect(5, 0, 2, c.h, P["red"])
        elif c.face == "back":
            c.rect(3, 4, 6, 5, w2)
    elif box == "Visor":
        c.gradient(P["gold"], P["gold2"])
        if c.face == "front":  # cracked, and there is a star in it
            line(c, 5, 0, 3, 3, BLACK)
            line(c, 3, 3, 5, 5, BLACK)
            line(c, 3, 3, 0, 4, BLACK)
            c.rect(6, 1, 2, 1, (255, 255, 255), True)
            c.put(6, 2, (255, 255, 255), True)
    elif box == "Bones":
        skin(c, b, lambda x, y, z, i, j: P["bone2"] if y < 2.2 else P["bone"])
    elif box.startswith("Eye"):
        skin(c, b, goo)
        if c.face == "front":
            c.border(mix(g, dk, 0.4))
        if c.face == "top":
            c.rect(1, 2, 3, 2, P["shine"], True)
    elif box.startswith("Stalk"):
        skin(c, b, goo)
        c.stripes(mix(g, dk, 0.5), 3, 1, start=1, vertical=False)
    else:  # arms
        skin(c, b, goo)
        if c.face == "top":
            c.rect(1, 1, max(2, c.w // 3), 1, P["shine"], True)
        if box.startswith("Fist") and c.face == "front":
            for i in (2, 5):
                c.rect(i, 5, 1, 4, dk)


P_GLOOP = pal((92, 222, 36), (26, 138, 40), (60, 190, 40), (168, 250, 70), shine=(236, 255, 190), gum=(196, 34, 122), gum2=(120, 14, 88), tongue=(255, 96, 160), tooth=(250, 255, 214),
              white=(240, 242, 250), white2=(170, 178, 204), red=(240, 60, 60), gold=(255, 214, 90), gold2=(220, 120, 40), bone=(255, 250, 226), bone2=(206, 200, 176), lid=(70, 190, 36))


def gl_eyes(t, amp=0.2, f=1, lean=0.0, out=0.28):
    """the three stalks sway like jelly, each with its own mind"""
    p = {}
    for n, ph, side in (("A", 0.0, 0), ("R", 2.0, 1), ("L", 4.1, -1)):
        a, b_ = ("StalkA1", "StalkA2") if n == "A" else ("Stalk1" + n, "Stalk2" + n)
        p[a] = (lean + amp * s(f * t, ph), 0, -side * out + amp * 0.8 * s(f * t, ph + 1.3))
        p[b_] = (lean * 0.8 + 1.4 * amp * s(f * t, ph - 0.9), 0, side * out * 0.5 + 1.2 * amp * s(f * t, ph + 0.4))
        p["Eye" + n] = (-lean * 1.4 - 1.3 * amp * s(f * t, ph - 1.7), 0.25 * amp * s(f * t, ph), -1.0 * amp * s(f * t, ph - 0.6) + side * out * 0.4)
    return p


def gl_inside(t, f=1):
    """what it ate drifts round in the jelly"""
    return {"Helmet": (0.35 * s(f * t, 1.0), 0.45 + 0.5 * s(f * t), 0.30 * s(f * t, 2.0)), "Bones": (0.18 * s(f * t, 0.6), 0.45 + 0.30 * s(f * t, 2.6), 0.22 + 0.2 * s(f * t, 1.1)), "Bubbles": (0, 0.7 * s(f * t, 0.5), 0.25 * s(f * t, 2.2)), "Core": (0.4 * s(f * t), 0.5 * s(f * t, 1), 0)}


def gl_jelly(t, a, f=1):
    """wobble: every layer leans a beat later than the one below"""
    return {"Up": (0.6 * a * s(f * t, -0.7), 0.4 * a * s(f * t, 1.0), a * s(f * t, -0.4)), "Cap": (0.5 * a * s(f * t, -1.5), 0, 0.8 * a * s(f * t, -1.3)), "Puddle": (0, 0.8 * a * s(f * t, 0.6), 0),
            "DripF": (0.5 * a * s(f * t, -1.8), 0, 0), "DripB": (0.5 * a * s(f * t, -1.8), 0, 0), "DripL": (0, 0, 0.5 * a * s(f * t, -1.6)), "DripR": (0, 0, 0.5 * a * s(f * t, -1.6))}


def gl_arms(up, reach, amp=0.0, f=1, t=0.0, curl=0.5):
    w = s(f * t)
    return both({"Arm1R": (0, reach, PI / 2 + up + amp * w), "Arm2R": (curl + 0.6 * amp * s(f * t, -0.8), 0, 0.4 * up + 0.8 * amp * s(f * t, -0.9)), "FistR": (0.3, 0, amp * s(f * t, -1.7))})


def gl_swim(t):  # oozes: gathers itself up, then slops forward
    g = 0.5 - 0.5 * math.cos(TAU * t)
    pose = add(gl_eyes(t, 0.20, 1, 0.10 * s(t, 1.0)), gl_inside(t), gl_jelly(t, 0.10), gl_arms(0.10, 0.45, 0.35, 1, t), {"Up": (0.14 * g, 0, 0), "Tongue": (-0.05, 0, 0)})
    return pose, (0.15 * s(t), 0.75 * g, 0.7 * s(t, 1.4), 0.08 * s(t, 0.9), 0.08 * s(t), 0.05 * s(t, 2.0))


def gl_chase(t):  # bounces after you, mouth flapping at every landing
    h = abs(math.sin(PI * 2 * t))
    pose = add(gl_eyes(t, 0.30, 2, -0.35), gl_inside(t, 2), gl_jelly(t, 0.13, 2), gl_arms(0.45, 0.95, 0.55, 2, t, 0.2), {"Up": (0.60 * h, 0, 0), "Tongue": (0.35 * h, 0.35 * s(t), 0), "Bubbles": (0, 0, 0.3)})
    return pose, (0.4 * s(t), 3.2 * h, 0, -0.10 + 0.16 * math.cos(TAU * 2 * t) * 0.6, 0.10 * s(t, 1.0), 0.10 * s(t))


def gl_idle(t):
    k = bump(t, 0.52, 0.80)  # hic! a burp makes all three eyes jump
    pose = add(gl_eyes(t, 0.16, 1), gl_inside(t), gl_jelly(t, 0.07), gl_arms(-0.25, 0.35, 0.18, 1, t), {
        "Up": (0.34 * k, 0, 0), "Tongue": (0.25 * k, 0, 0), "EyeA": (0, 0.5 * s(t), 0), "EyeL": (0, 0.45 * s(t, 2.4), 0), "EyeR": (0, -0.45 * s(t, 1.2), 0),
        "StalkA1": (-0.25 * k, 0, 0), "Stalk1L": (-0.2 * k, 0, 0.35 * k), "Stalk1R": (-0.2 * k, 0, -0.35 * k)})
    return pose, (0, 0.18 * s(t, -0.5), 0, 0.03 * s(t), 0, 0.03 * s(t, 1.0))


def gl_sleep(t):  # a melted heap, eyes flopped over the side, tongue hanging out
    b = s(t)
    pose = add(gl_inside(t), gl_jelly(t, 0.025), gl_arms(-0.52, 0.75, 0.03, 1, t, 0.5), {
        "Up": (0.10 + 0.05 * b, 0, 0), "Cap": (0, 0, 0), "Tongue": (-0.10, 0.12, 0), "StalkA1": (-0.75 + 0.05 * b, 0, 0.25), "StalkA2": (-0.95, 0, 0.1), "EyeA": (0.55, 0, 0.12 + 0.05 * s(t, -0.8)),
        "Stalk1R": (-0.2, 0, -0.85 - 0.04 * b), "Stalk2R": (0, 0, -0.85), "EyeR": (0, 0, 0.35), "Stalk1L": (-0.3, 0, 0.75 + 0.04 * b), "Stalk2L": (0, 0, 0.95), "EyeL": (0, 0, -0.3)})
    return pose, (0, -0.10 + 0.08 * b, 0, 0, 0, 0.01 * b)


def gl_attack(t):  # the whole blob is a mouth
    rest = gl_swim(0)
    base = add(gl_eyes(0, 0), {"Bones": (0, 0.45, 0.22), "Helmet": (0, 0.45, 0)})
    coil = (add(base, gl_arms(0.7, -0.5), {"Up": (0.22, 0, 0), "StalkA1": (0.5, 0, 0), "Stalk1L": (0.4, 0, 0), "Stalk1R": (0.4, 0, 0)}), (0, 0.9, 2.4, 0.26, 0, 0))
    gape = (add(base, gl_arms(0.75, 0.5, curl=0.2), {"Up": (1.18, 0, 0), "Cap": (0.10, 0, 0), "Tongue": (0.45, 0, 0), "StalkA1": (-0.55, 0, 0), "StalkA2": (-0.45, 0, 0), "Stalk1L": (-0.4, 0, 0.3), "Stalk1R": (-0.4, 0, -0.3)}), (0, 3.4, -2.2, 0.16, 0, 0))
    shut = (add(base, gl_arms(0.0, 1.45, curl=0.9), {"Up": (-0.10, 0, 0), "Tongue": (0, 0, 0), "StalkA1": (-0.75, 0, 0), "StalkA2": (-0.6, 0, 0), "Stalk1L": (-0.7, 0, 0), "Stalk1R": (-0.7, 0, 0)}), (0, 0.0, -5.0, -0.12, 0, 0))
    chew = (add(base, gl_arms(-0.2, 0.8), {"Up": (0.05, 0, 0), "StalkA1": (0.25, 0, 0)}), (0, 0.2, -3.0, 0.05, 0, 0))
    pose, root = keys(t, (0, rest), (0.24, coil, ease_out), (0.30, coil), (0.43, gape, ease_out), (0.50, shut, ease_in), (0.58, shut), (0.72, chew), (1, rest))
    k = ring(t, 0.50, 4, 3.2)
    pose = add(pose, {"Up": (0.20 * k, 0, 0.20 * k), "Cap": (0, 0, 0.22 * ring(t, 0.53, 4, 3)), "StalkA1": (0.5 * ring(t, 0.52, 3, 3), 0, 0.3 * k), "Stalk1L": (0.5 * ring(t, 0.54, 3, 3), 0, 0), "Stalk1R": (0.5 * ring(t, 0.53, 3.5, 3), 0, 0),
                      "Bones": (0, 1.2 * ring(t, 0.5, 1.5, 3), 0.8 * k), "Helmet": (1.0 * ring(t, 0.5, 1.5, 3), 0, 0.6 * k)})
    return pose, root


def gl_wake(t):  # the eyes pop up one after the other
    a, z = gl_sleep(0), gl_idle(0)
    pose, root = keys(t, (0, a), (0.66, z), (1, z))
    for names, t0 in ((("StalkA1", "StalkA2", "EyeA"), 0.10), (("Stalk1L", "Stalk2L", "EyeL"), 0.26), (("Stalk1R", "Stalk2R", "EyeR"), 0.40)):
        k = back_out((t - t0) / 0.13, 3.2)
        w = ring(t, t0 + 0.12, 4, 4)
        for q, n in enumerate(names):
            pa, pz = a[0].get(n, (0, 0, 0)), z[0].get(n, (0, 0, 0))
            pose[n] = tuple(pa[i] + (pz[i] - pa[i]) * (k if t > t0 else 0) + (0.25 * w * (1 if i == 2 else 0.4) if i != 1 else 0) for i in range(3))
    j = bump(t, 0.50, 0.80)
    pose = add(pose, {"Up": (0.5 * j, 0, 0.15 * ring(t, 0.5, 4, 3)), "Tongue": (0.4 * j, 0, 0), "Cap": (0, 0, 0.12 * ring(t, 0.55, 4, 3))}, both({"Arm1R": (0, 0, 0.9 * j)}))
    return pose, (root[0], root[1] + 2.6 * bump(t, 0.50, 0.78), root[2], root[3], root[4], root[5])


guardian("Gloop Lurker", gloop(), P_GLOOP, paint_gloop, clipset(
    "GloopLurkerClips", (2.2, gl_swim), (1.0, gl_chase), (4.0, gl_idle), (4.4, gl_sleep), (1.2, gl_attack), (1.5, gl_wake), 0.6), 20,
    [Eye("EyeA", 1, 1, 11, 10, "front", white=(255, 255, 255), pupil=(60, 10, 70), pupil_at=(3, 3)),
     *[Eye("Eye" + q, 1, 1, 8, 8, "front", white=(255, 255, 255), pupil=(200, 20, 120) if q == "R" else (20, 60, 160), pupil_at=(2, 3)) for q in "LR"]], GRAVEYARD)


# ================================================================ COSMONAUT CRAB: one small claw for a crab...
def cosmonaut():
    b = [
        flat("Body", "top", 5.6, [blob(0, 0, 9.4, 7.4, 3.4)], (0, 4.6, 0), 4.2),
        flat("Hood", "top", 8.4, [blob(0, 0.3, 7.6, 6.4, 3.2)], (0, 7.6, 0.3), 1.6, "Body"),
        flat("Collar", "front", -3.75, [ball(0, 6.1, 3.35)], (0, 6.1, -3.4), 1.0, "Body", cut=[ball(0, 6.1, 2.4)]),
        flat("Visor", "front", -3.75, [ball(0, 6.1, 2.75)], (0, 6.1, -3.4), 1.4, "Body"),
        cube("Pack", (0, 7.5, 4.9), (6.0, 5.67, 3.0), "Body", (0, 7.0, 3.6)),
        flat("Flame", "front", 5.0, [[(-2.4, 5.0), (-1.0, 5.0), (-0.9, 7.4), (-1.35, 8.4), (-1.7, 9.7), (-2.05, 8.4), (-2.5, 7.4)], [(1.0, 5.0), (2.4, 5.0), (2.5, 7.4), (2.05, 8.4), (1.7, 9.7), (1.35, 8.4), (0.9, 7.4)]], (0, 4.95, 5.0), 1.0, "Pack", glow=(255, 130, 20), light=0),
        cube("Pole", (2.2, 13.2, 4.6), (0.5, 6.67, 0.5), "Pack", (2.2, 10.2, 4.6)),
        flat("Flag", "side", 2.2, [[(4.9, 16.4), (4.9, 12.6), (6.4, 12.8), (8.0, 12.4), (9.6, 12.7), (9.6, 16.5), (8.0, 16.2), (6.4, 16.6)]], (2.2, 14.6, 4.8), 0.4, "Pole"),
    ]
    b += two(cube("StalkR", (1.9, 10.1, -1.6), (1.33, 2.67, 1.33), "Hood", (1.9, 9.0, -1.6)),
             cube("EyeR", (1.9, 12.4, -1.7), (2.67, 2.67, 2.67), "StalkR", (1.9, 11.2, -1.6)),
             flat("BubbleR", "top", 12.5, [blob(1.9, -1.7, 4.0, 4.0, 2.8)], (1.9, 11.2, -1.7), 3.6, "StalkR", glass=(190, 240, 255, 0.78)),
             cube("ArmR", (5.4, 5.4, -4.0), (2.0, 2.0, 4.0), "Body", (4.2, 5.4, -2.4)),
             cube("ForeR", (5.4, 5.4, -7.2), (1.33, 1.33, 3.67), "ArmR", (5.4, 5.4, -5.8)),
             flat("ClawR", "top", 5.4, [[(4.6, -8.3), (6.8, -8.3), (8.6, -9.8), (8.9, -11.6), (7.9, -13.6), (6.3, -14.6), (6.6, -12.8), (6.6, -11.0), (5.6, -10.0), (4.6, -9.8)]], (6.0, 5.4, -8.6), 2.33, "ForeR"),
             flat("PinchR", "top", 5.4, [[(5.8, -8.6), (4.6, -8.6), (3.0, -9.8), (2.8, -11.4), (3.6, -13.2), (5.2, -14.2), (4.8, -12.4), (4.7, -11.0), (5.5, -10.0)]], (5.2, 5.4, -8.8), 1.8, "ForeR"))
    for k, z in enumerate((-1.6, 0.8, 3.0)):
        b += two(cube(f"Leg{k + 1}R", (6.2, 4.6, z), (3.67, 1.67, 1.67), "Body", (4.6, 4.6, z)),
                 cube(f"Boot{k + 1}R", (7.6, 2.3, z), (1.67, 4.6, 1.67), f"Leg{k + 1}R", (7.6, 4.6, z)))
    return b


def paint_crab(c, box, P):
    b = P["_b"][box]
    w, w2, w3, org, dk = P["top"], P["belly"], P["shade"], P["orange"], P["seam"]
    c.fill(w)
    if box in ("Body", "Hood"):
        def suit(x, y, z, i, j):
            if c.face in ("left", "right") or c.face == "bottom":
                return w3
            if abs(abs(x) - 2.9) < 0.18 and box == "Body":
                return w3
            if box == "Hood":
                if math.hypot(x, z + 0.3) > 2.95 and abs(x) < 9:
                    return w2 if math.hypot(x, z) < 3.3 else None
                return org if abs(x) < 0.55 else None
            return None
        skin(c, b, suit)
        rim(c, b, w2 if box == "Body" else org)
    elif box == "Collar":
        rim(c, b, w3)
        skin(c, b, lambda x, y, z, i, j: P["steel"] if abs((math.atan2(y - 6.1, x) / TAU * 8) % 1 - 0.5) < 0.12 else None)
    elif box == "Visor":  # a gold mirror: sky, a horizon, the planet it is walking towards
        def gold(x, y, z, i, j):
            v = (y - 3.35) / 5.5
            q = v + 0.10 * (x + 1) + 0.05 * math.sin(x * 1.4)
            if 0.34 < q < 0.42:
                return P["gold3"], True
            return ramp([(255, 176, 60), P["gold2"], (214, 92, 28), (240, 140, 36), P["gold"], (255, 226, 110), (255, 246, 190)], q), True
        skin(c, b, gold)
        if c.face == "front":
            for i, j in ((3, 6), (3, 5), (3, 4), (4, 4), (4, 3), (5, 3), (5, 2), (6, 2), (3, 8)):
                c.put(i, j, (255, 255, 255), True)
            for i, j in ((11, 4), (10, 5), (11, 5), (12, 5), (11, 6)):  # a star mirrored in it
                c.put(i, j, (255, 255, 255), True)
    elif box == "Pack":
        c.fill(P["steel"])
        if c.face == "back":
            for x0 in (1, c.w - 8):
                c.rect(x0, 2, 7, c.h - 5, P["red"])
                c.rect(x0 + 1, 1, 5, 1, P["red"])
                c.rect(x0 + 1, 2, 2, c.h - 6, mix(P["red"], (255, 255, 255), 0.55))
                c.rect(x0 + 6, 2, 1, c.h - 5, mul(P["red"], 0.6))
                c.rect(x0, 11, 7, 1, w)
                c.rect(x0 + 1, c.h - 3, 5, 3, dk)
                c.rect(x0 + 2, c.h - 1, 3, 1, P["hot"], True)
            c.rect(c.w // 2 - 1, 3, 2, 2, (110, 255, 120), True)
            c.rect(c.w // 2 - 1, 7, 2, 2, (255, 220, 60), True)
        elif c.side:
            c.rect(1, 1, c.w - 2, c.h - 3, P["red"])
            c.rect(2, 1, 2, c.h - 4, mix(P["red"], (255, 255, 255), 0.55))
            c.rect(1, 11, c.w - 2, 1, w)
            c.rect(1, c.h - 2, c.w - 2, 2, dk)
        elif c.face == "bottom":
            c.fill(dk)
            c.rect(2, 2, 5, 5, P["hot"], True)
            c.rect(c.w - 7, 2, 5, 5, P["hot"], True)
        else:
            c.border(w3)
            c.rect(3, 3, 3, 3, dk)
            c.rect(c.w - 6, 3, 3, 3, dk)
    elif box == "Pole":
        c.fill(P["steel"])
    elif box == "Flag":
        c.fill(P["flag"])
        rim(c, b, P["flag2"])
        c.art(["..#..#..", ".##..##.", ".#....#.", "..####..", ".######.", ".#.##.#.", ".######.", "#.#..#.#"], 3, 2, True)
    elif box.startswith("Stalk"):
        c.stripes(w3, 3, 1, start=1, vertical=False)
    elif box.startswith("Eye"):
        c.fill(P["crab"])
        c.rect(0, c.h - 2, c.w, 2, P["crab2"])
        if c.face == "top":
            c.speckle(P["crab3"], 0.2)
    elif box.startswith("Arm"):
        if c.face not in ("front", "back"):
            c.stripes(w3, 4, 1, start=2, vertical=c.side)
        c.col(-1, org) if c.side else None
        if c.face in ("top", "bottom"):
            c.rect(0, 0, c.w, 2, org)
        elif c.side:
            c.rect(0, 0, 2, c.h, org)
    elif box.startswith("Fore"):
        c.fill(P["steel"])
        c.stripes(dk, 3, 1, vertical=c.side)
        if c.face == "top":
            c.stripes(dk, 3, 1, vertical=False)
    elif box.startswith(("Claw", "Pinch")):
        def grabber(x, y, z, i, j):
            if z > -9.2:
                return dk
            return org if noise(abs(x), 0, z, 1.4, 2) > 0.4 else mix(org, (255, 230, 120), 0.35)
        skin(c, b, grabber)
        rim(c, b, (206, 78, 24), False, 1, (255, 176, 84))
        skin(c, b, lambda x, y, z, i, j: None if z > -11.9 else P["grip"] if int((z + 20) * 1.5) % 2 else P["grip2"])  # rubber grips
        skin(c, b, lambda x, y, z, i, j: (P["steel"], True) if math.hypot(abs(x) - 5.6, z + 8.9) < 0.45 else None)
    elif box.startswith("Leg"):
        c.stripes(w3, 4, 1, start=2) if c.face not in ("left", "right") else None
        if c.face not in ("left", "right"):
            c.col(0 if box.endswith("L") else -1, org)
    elif box.startswith("Boot"):
        if c.face not in ("top", "bottom"):
            c.rect(0, 0, c.w, 2, org)
            c.row(3, w3)
            c.rect(0, c.h - 6, c.w, 6, P["steel"])
            c.rect(0, c.h - 6, c.w, 1, w)
            c.rect(0, c.h - 2, c.w, 2, dk)
        elif c.face == "bottom":
            c.fill(dk)




P_CRAB = pal((242, 244, 252), (150, 158, 196), (210, 216, 236), (255, 255, 255), shade=(172, 180, 214), orange=(255, 124, 34), seam=(62, 58, 96), steel=(156, 164, 192), red=(226, 52, 66), hot=(255, 170, 50),
             gold=(255, 196, 50), gold2=(236, 120, 30), gold3=(150, 66, 34), planet=(196, 90, 255), planet2=(120, 40, 190), flag=(255, 60, 170), flag2=(190, 24, 130), crab=(255, 96, 54), crab2=(214, 58, 44), crab3=(255, 150, 90),
             grip=(58, 54, 92), grip2=(112, 116, 156), lid=(214, 58, 44))
P_CRAB["#"] = (255, 255, 255)

CR_REST = both({"ArmR": (0.15, -0.45, 0), "ForeR": (0.10, 0.50, 0.75), "ClawR": (0, -0.10, 0), "PinchR": (0, 0.10, 0)})


def cr_legs(t, step=0.35, lift=0.30, f=1, spread=0.42, knee=-0.20):
    """six boots walk in two tripods"""
    p = {}
    for k in range(3):
        for q, sg in (("L", -1), ("R", 1)):
            ph = PI if (k + (sg > 0)) % 2 else 0.0
            up = max(0.0, s(f * t, ph))
            turn_ = (0.35, 0.0, -0.35)[k] + step * math.cos(TAU * f * t + ph) * 0.8
            p[f"Leg{k + 1}{q}"] = (0, sg * turn_, sg * (spread + lift * up))
            p[f"Boot{k + 1}{q}"] = (0, 0, sg * (knee - lift * 0.9 * up))
    return p


def cr_snap(k):
    """k = 0 closed .. 1 wide open"""
    return both({"ClawR": (0, -0.55 * k, 0), "PinchR": (0, 0.55 * k, 0)})


def cr_eyes(t, a=0.12, f=1):
    return {"StalkL": (a * s(f * t), 0, a * s(f * t, 1)), "StalkR": (a * s(f * t, 0.7), 0, a * s(f * t, 2)), "EyeL": (0, a * 1.5 * s(f * t, 2), 0), "EyeR": (0, a * 1.5 * s(f * t, 2.3), 0)}


def cr_flag(t, f=1, a=0.35):
    return {"Pole": (0.08 * s(f * t), 0, 0.10 * s(f * t, 1)), "Flag": (0, a * s(f * t, -0.9), 0)}


def cr_flame(k, j=0.0, back=0.0):
    """k = 0: tucked up inside the pack, 1: burning out of the nozzles"""
    return {"Flame": ((2.85 - back) * k + j, 0, 0)}


def cr_swim(t):  # the moon walk: long floaty steps
    h = 0.5 - 0.5 * math.cos(TAU * 2 * t)
    pose = add(CR_REST, cr_legs(t, 0.42, 0.42), cr_eyes(t, 0.10), cr_flag(t, 2), cr_snap(0.35 + 0.35 * s(2 * t)), both({"ArmR": (0.22 * s(2 * t, -0.6), 0, 0)}), {"Hood": (0.03 * s(2 * t), 0, 0)})
    return pose, (0.25 * s(t), 1.0 * h, 0, 0.06 * s(2 * t, 0.8), 0.06 * s(t), 0.09 * s(t, 0.4))


def cr_chase(t):  # full jetpack, legs trailing, grabbers clacking
    k = 0.5 + 0.5 * s(2 * t)
    pose = add(CR_REST, cr_eyes(t, 0.14, 2), cr_flag(t, 3, 0.45), cr_snap(0.2 + 0.9 * k), cr_flame(1, 0.10 * s(5 * t), 0.75), both({"ArmR": (0.35 + 0.16 * s(2 * t, 1), 0.10, 0), "StalkR": (0.45, 0, 0), "EyeR": (-0.2, 0, 0)}), {"Pole": (-0.25, 0, 0)})
    for i in range(3):
        for q, sg in (("L", -1), ("R", 1)):
            pose[f"Leg{i + 1}{q}"] = (0, sg * (-0.45 - 0.12 * i), sg * (0.10 + 0.16 * s(2 * t, i * 1.1 + sg)))
            pose[f"Boot{i + 1}{q}"] = (-0.75, 0, sg * (0.25 + 0.20 * s(2 * t, i * 1.1 + sg - 1)))
    return pose, (0.5 * s(t), 3.0 + 0.6 * s(2 * t), 0, -0.16 + 0.05 * s(2 * t, 1), 0.10 * s(t, 1), 0.16 * s(t, 2))


def cr_idle(t):
    k = bump(t, 0.30, 0.78)  # stands to attention and salutes the flag
    pose = add(CR_REST, cr_legs(0.25, 0, 0, 0), cr_eyes(t, 0.08), cr_flag(t, 2, 0.30), cr_snap(0.30 + 0.25 * s(3 * t) * (1 - k)), {
        "ArmR": (1.05 * k, 0.25 * k, 0), "ForeR": (0.75 * k, 0.55 * k, 0), "ArmL": (-0.30 * k + 0.05 * s(t), 0, 0), "Hood": (0.02 * s(t), 0, 0)})
    return pose, (0, 0.10 * s(2 * t) + 0.35 * k, 0, 0.09 * k, 0, 0.02 * s(t))


def cr_sleep(t):  # sat down in the dust, claws in its lap, one eye drooping lower than the other
    b = s(t)
    pose = add(CR_REST, cr_flag(t, 1, 0.10), both({"ArmR": (-0.42 + 0.02 * b, 0.30, 0), "ForeR": (0.25, 0.5, 0)}), {
        "StalkL": (-0.35 + 0.04 * b, 0, 0.28), "StalkR": (-0.15 + 0.04 * b, 0, -0.45), "EyeL": (-0.2, 0, 0.1), "EyeR": (-0.2, 0, -0.2), "Pole": (0.22, 0, -0.12), "Hood": (-0.03 + 0.02 * b, 0, 0)})
    for i in range(3):
        for q, sg in (("L", -1), ("R", 1)):
            pose[f"Leg{i + 1}{q}"] = (0, sg * (0.45, 0.0, -0.45)[i], sg * (0.52 - 0.02 * b))
            pose[f"Boot{i + 1}{q}"] = (0, 0, sg * -0.95)
    return pose, (0, -2.55 + 0.10 * b, 0, 0.02 * b, 0, 0.03)


def cr_attack(t):
    rest = cr_swim(0)
    legs = cr_legs(0.25, 0, 0, 0)
    pull = (add(CR_REST, legs, cr_snap(1.35), both({"ArmR": (0.55, -0.95, 0), "ForeR": (0.2, 0.35, 0), "StalkR": (-0.35, 0, 0)}), {"Pole": (0.3, 0, 0)}), (0, -0.9, 2.6, 0.20, 0, 0))
    fly = (add(CR_REST, legs, cr_snap(1.35), both({"ArmR": (0.10, -0.05, 0), "ForeR": (0, 0.05, 0), "StalkR": (0.4, 0, 0)}), {"Pole": (-0.4, 0, 0)}), (0, 1.8, -4.2, -0.14, 0, 0))
    grab = (add(CR_REST, legs, cr_snap(-0.35), both({"ArmR": (-0.08, 0.22, 0), "ForeR": (0, 0.10, 0), "StalkR": (-0.2, 0, 0)}), {"Pole": (-0.5, 0, 0)}), (0, 0.6, -5.4, -0.20, 0, 0))
    shake = (add(CR_REST, legs, cr_snap(-0.35), both({"ArmR": (0.55, 0.20, 0), "ForeR": (0.2, 0.2, 0)})), (0, 0.4, -2.6, 0.12, 0, 0))
    pose, root = keys(t, (0, rest), (0.27, pull, ease_out), (0.34, pull), (0.46, fly, ease_in), (0.51, grab, ease_in), (0.60, grab), (0.74, shake), (0.82, shake), (1, rest))
    k = ring(t, 0.51, 4, 3.5)
    g = gate(t, 0.36, 0.58, 0.06)
    return add(pose, cr_flame(g, 0.12 * g * s(9 * t), 0.75), {"StalkL": (0.5 * k, 0, 0.25 * k), "StalkR": (0.5 * k, 0, -0.2 * k), "Flag": (0, 0.7 * ring(t, 0.4, 3, 2), 0)}, both({"ArmR": (0.12 * k, 0, 0)})), root


def cr_wake(t):  # the jetpack goes off by itself
    a, z = cr_sleep(0), cr_idle(0)
    alarm = (add(a[0], {"StalkL": (0.45, 0, -0.28), "StalkR": (0.25, 0, 0.45)}), a[1])
    up = (add(CR_REST, cr_snap(1.2), both({"ArmR": (0.9, -0.7, 0), "Leg1R": (0, 0.35, -0.25), "Leg2R": (0, 0, -0.25), "Leg3R": (0, -0.35, -0.25), "Boot1R": (0, 0, 0.35), "Boot2R": (0, 0, 0.35), "Boot3R": (0, 0, 0.35)}), {"Pole": (0.3, 0, 0)}), (0, 5.2, 0, 0.12, 0, 0))
    land = (add(z[0], both({"Leg1R": (0, 0, 0.35), "Leg2R": (0, 0, 0.35), "Leg3R": (0, 0, 0.35), "Boot1R": (0, 0, -0.55), "Boot2R": (0, 0, -0.55), "Boot3R": (0, 0, -0.55), "ArmR": (-0.3, 0, 0)})), (0, -1.5, 0, 0, 0, 0))
    pose, root = keys(t, (0, a), (0.10, a), (0.16, alarm, ease_out), (0.28, alarm), (0.46, up, ease_out), (0.56, up), (0.70, land, ease_in), (0.84, z, back_out), (1, z))
    g = gate(t, 0.29, 0.58, 0.05)
    return add(pose, cr_flame(g, 0.12 * g * s(10 * t)), {"Flag": (0, 0.8 * ring(t, 0.3, 4, 2), 0), "StalkL": (0, 0, 0.35 * ring(t, 0.7, 3, 3)), "StalkR": (0, 0, -0.35 * ring(t, 0.7, 3, 3))}), (root[0], root[1], root[2], root[3], root[4], root[5] + 0.12 * ring(t, 0.30, 4, 3))


def crab_eye(q):
    a = dict(white=(255, 255, 250), pupil=(30, 16, 50))
    side = "right" if q == "R" else "left"
    return [Eye("Eye" + q, 0, 1, 5, 5, side, pupil_at=(0, 2), **a), Eye("Eye" + q, 0, 1, 8, 5, "front", pupil_at=(1 if q == "R" else 3, 2), **a)]


guardian("Cosmonaut Crab", cosmonaut(), P_CRAB, paint_crab, clipset(
    "CosmonautCrabClips", (2.0, cr_swim), (0.9, cr_chase), (4.4, cr_idle), (4.0, cr_sleep), (1.0, cr_attack), (1.4, cr_wake), 0.51), 20,
    [*crab_eye("L"), *crab_eye("R")], GRAVEYARD)


# ================================================================ LASER BARRACUDA: a chrome torpedo with one red eye
RED = (255, 24, 40)


def barracuda():
    y = 4.6
    b = [
        cube("Body1", (0, y, -1.6), (3.67, 4.0, 6.0), None, (0, y, 0)),
        flat("Head", "side", 0, [[(-4.0, 6.9), (-4.0, 4.1), (-13.4, 4.1), (-13.4, 4.9), (-9.4, 5.9), (-7.4, 6.9)]], (0, y, -4.2), 3.33, "Body1"),
        cube("Visor", (0, 6.5, -7.2), (4.0, 1.67, 3.67), "Head"),
        cube("Scan", (0, 6.5, -9.1), (0.8, 1.0, 0.5), "Visor", (0, 6.5, -1.4), glow=RED, light=14),
        flat("Jaw", "side", 0, [[(-4.4, 4.1), (-4.4, 2.3), (-7.0, 2.2), (-12.0, 3.0), (-13.8, 3.6), (-13.8, 4.1)]], (0, 3.9, -4.9), 3.0, "Head"),
        cube("Laser", (0, 5.5, -3.6), (0.6, 0.6, 9.6), "Head", (0, 5.5, -8.4), glow=(255, 30, 60)),
        cube("Body2", (0, y, 3.1), (3.33, 3.67, 4.0), "Body1", (0, y, 1.4)),
        cube("Body3", (0, y, 6.6), (2.67, 3.0, 3.67), "Body2", (0, y, 5.1)),
        cube("TailBase", (0, y, 9.3), (1.67, 2.0, 2.33), "Body3", (0, y, 8.3)),
        flat("Tail", "side", 0, [[(9.6, 5.2), (11.0, 6.6), (12.6, 9.6), (14.0, 10.2), (13.0, 7.2), (12.0, 4.6), (13.0, 2.0), (14.0, -0.6), (12.6, 0.0), (11.0, 2.6), (9.6, 4.0)]], (0, y, 10.2), 0.67, "TailBase"),
        flat("Dorsal", "side", 0, [[(-1.6, 6.5), (0.6, 9.4), (2.6, 9.9), (1.9, 7.8), (2.1, 6.5)]], (0, 6.5, -1.0), 0.67, "Body1"),
        flat("Dorsal2", "side", 0, [[(5.3, 6.0), (6.8, 8.2), (8.4, 8.6), (7.9, 7.0), (8.1, 6.0)]], (0, 6.0, 5.6), 0.5, "Body3"),
        flat("Anal", "side", 0, [[(5.3, 3.2), (6.8, 1.0), (8.4, 0.6), (7.9, 2.2), (8.1, 3.2)]], (0, 3.2, 5.6), 0.5, "Body3"),
        cube("GlowA", (0, 4.45, -1.3), (3.93, 0.33, 5.0), "Body1", (0, y, 0), glow=(20, 200, 255)),
        cube("GlowB", (0, 4.45, 3.3), (3.6, 0.33, 3.0), "Body2", (0, y, 1.4), glow=(20, 200, 255)),
        cube("GlowC", (0, 4.45, 6.7), (2.93, 0.33, 2.67), "Body3", (0, y, 5.1), glow=(20, 200, 255)),
    ]
    up = [(-12.7 + 1.5 * k, 0.6, (2.1, 1.3, 1.9, 1.2, 1.5)[k]) for k in range(5)]
    lo = [(-12.0 + 1.5 * k, 0.55, (1.8, 1.1, 1.6, 1.0, 1.2)[k]) for k in range(5)]
    b.append(flat("TeethF", "front", -13.1, [[(x - 0.5, 4.35), (x + 0.5, 4.35), (x, 2.7)] for x in (-1.0, 0.0, 1.0)], (0, 4.2, -13), 0.4, "Head", glow=(255, 20, 70)))
    b += two(flat("TeethR", "side", 1.45, [[(z - w, 4.35), (z + w, 4.35), (z + 0.1, 4.2 - h)] for z, w, h in up], (1.45, 4.2, -9), 0.4, "Head", glow=(255, 20, 70)),
             flat("FangsR", "side", 1.1, [[(z - w, 3.4), (z + w, 3.4), (z + 0.1, 3.6 + h)] for z, w, h in lo], (1.1, 3.6, -9), 0.4, "Jaw", glow=(255, 20, 70)),
             flat("PecR", "top", 3.2, [[(1.5, -3.2), (1.5, -0.6), (4.6, 1.6), (7.2, 2.6), (6.4, 0.4), (3.6, -2.2)]], (1.7, 3.2, -2.0), 0.6, "Body1"),
             cube("EngineR", (3.1, 5.4, 3.0), (2.0, 2.0, 5.33), "Body2", (1.9, 5.4, 2.6)),
             flat("JetR", "side", 3.1, [[(5.3, 6.1), (5.3, 4.7), (3.4, 4.9), (1.0, 5.4), (3.4, 5.9)]], (3.1, 5.4, 5.5), 1.0, "EngineR", glow=(30, 150, 255)))
    return b


STEEL = [(196, 212, 244), (150, 172, 218), (178, 198, 236), (255, 255, 255), (206, 222, 248), (92, 104, 150), (56, 58, 98), (104, 108, 154), (150, 154, 196)]


def paint_barracuda(c, box, P):
    b = P["_b"][box]
    dk, sm, red = P["dark"], P["seam"], P["red"]
    if box in ("Body1", "Body2", "Body3", "TailBase"):
        chrome(c, stops=STEEL)
        if c.face in ("front", "back"):
            c.fill(sm)
            c.border(dk)
        else:
            along = c.w if c.side else c.h
            for k in (0, along - 1):
                (c.col if c.side else c.row)(k, sm)
            (c.col if c.side else c.row)(1, (250, 253, 255))
            if c.face == "top":
                for j in range(2, c.h - 1):
                    for i in range(c.w):
                        c.put(i, j, P["blue"] if abs(i + 0.5 - c.w / 2) < 1.1 else (250, 253, 255) if (i * 2 + j) % 9 < 2 else (150, 168, 212) if abs(i + 0.5 - c.w / 2) < 3.2 else (186, 202, 236))
            if c.side and box == "Body1":  # gill vents and a hatch
                for i in (4, 6, 8):
                    c.rect(i, 2, 1, 3, sm)
                c.rect(12, 1, 4, 4, (232, 240, 252))
                c.put(12, 1, sm), c.put(15, 1, sm), c.put(12, 4, sm), c.put(15, 4, sm)
                c.rect(11, 9, 6, 2, P["yellow"])
                for i in (12, 14, 16):
                    c.rect(i, 9, 1, 1, BLACK)
                    c.rect(i - 1, 10, 1, 1, BLACK)
            if c.side and box == "Body2":
                c.rect(4, 9, 5, 1, red)
    elif box == "Head":
        def f(x, y, z, i, j):
            top = 6.9 if z > -7.4 else 4.9 + (z + 13.4) * 0.27 if z < -9.4 else 5.98 + (z + 9.4) * 0.46
            k = (top - y) / max(0.8, top - 4.1)
            col = ramp([(214, 228, 252), (160, 180, 222), (206, 220, 246), (96, 106, 150), (66, 70, 110)], k)
            if abs(z + 5.0) < 0.17:
                return sm
            if z < -12.8:
                return mix(col, sm, 0.55)
            if c.face in ("left", "right") and 0.22 < k < 0.36:
                return (255, 255, 255), True
            if z > -5.0:
                return mix(col, P["blue"], 0.25)
            if math.hypot(z + 11.6, y - 4.95) < 0.3:
                return sm
            return col
        skin(c, b, f)
    elif box == "Jaw":
        def f(x, y, z, i, j):
            if y > 3.75:
                return P["mouth"]
            if z < -13.0:
                return sm
            return ramp([(74, 78, 116), (120, 128, 170), (196, 208, 236), (232, 240, 252)], (y - 2.2) / 1.6)
        skin(c, b, f)
    elif box == "Visor":
        c.fill(dk)
        c.row(0, (120, 124, 164))
        if c.side:
            c.rect(c.w - 3, 0, 3, c.h, sm)
        if c.face == "top":
            chrome(c, stops=STEEL)
            c.border(sm)
        if c.face == "front" or c.side:
            for j in range(1, c.h - 1):
                for i in range(1, c.w - (3 if c.side else 1)):
                    c.put(i, j, (62, 8, 24) if j != 2 else (104, 10, 30), True)
    elif box.startswith("Engine"):
        c.fill((206, 216, 240))
        if c.face == "back":
            c.border(dk)
            c.rect(1, 1, c.w - 2, c.h - 2, P["jet"], True)
        elif c.face == "front":
            c.border((240, 246, 255))
            c.rect(1, 1, c.w - 2, c.h - 2, dk)
            c.rect(2, 2, c.w - 4, c.h - 4, (90, 96, 140))
        else:
            chrome(c, stops=[(255, 255, 255), (190, 206, 238), (120, 130, 172), (84, 88, 130)])
            n = c.w if c.side else c.h
            put = c.col if c.side else c.row
            put(2, red), put(3, red), put(n - 1, dk), put(n - 2, dk), put(n - 4, sm)
    else:  # blades
        dorsal = box in ("Tail", "Dorsal", "Dorsal2", "Anal")

        def f(x, y, z, i, j):
            k = noise(x, y * 0.2, z * 0.2, 1.0, 3)
            return mix((196, 208, 236), (150, 162, 204), k)
        skin(c, b, f)
        rim(c, b, P["blue"], True, 1, (90, 100, 146))
        if box == "Tail":
            skin(c, b, lambda x, y, z, i, j: sm if abs(z - 11.4 - abs(y - 4.6) * 0.32) < 0.2 else None)


P_BARRA = pal((206, 220, 244), (62, 66, 104), (232, 240, 252), (255, 255, 255), dark=(34, 32, 58), seam=(70, 74, 112), red=(236, 34, 62), blue=(40, 170, 255), yellow=(255, 206, 40), mouth=(70, 14, 40), jet=(120, 220, 255), lid=(176, 190, 224))


def ba_scan(t, f=1, k=1.0):
    """the eye runs from side to side, waiting a moment at each end"""
    a = s(f * t)
    return {"Scan": (0, 0.19 * k * max(-1, min(1, 1.35 * a)), 0)}


SCAN_OFF = {"Scan": (-0.2, 0, 0)}  # sunk into the snout and out of sight


def ba_jets(k, j=0.0):
    """k = 0: flames folded away inside the engines, 1: burning backwards"""
    return {"JetR": (2.92 * k + j, 0, 0), "JetL": (2.92 * k - j, 0, 0)}


def ba_body(t, amp, f=1, lag=0.85):
    return swish(f * t, ["Body2", "Body3", "TailBase", "Tail"], amp, lag=lag, grow=1.1)


def ba_fins(up, amp=0.0, f=1, t=0.0):
    return both({"PecR": (0.3 * amp * s(f * t, 1), 0, up + amp * s(f * t))})


def ba_swim(t):
    pose = add(ba_body(t, 0.42), ba_scan(t, 1), ba_jets(1, 0.05 * s(6 * t)), ba_fins(-0.18, 0.12, 1, t), {"Head": (0.05, 0.08 * s(t, 0.6), 0), "Jaw": (-0.22 - 0.05 * s(t, 1), 0, 0)})
    return pose, (0.1 * s(t, 2), 0.35 * s(t, 0.3), 0, 0.04 * s(t, 1.6), 0.09 * s(t, 3.6), 0.05 * s(t, 0.8))


def ba_chase(t):  # locked on: rolls like a torpedo finding its line, jaw chattering
    jaw = 0.5 + 0.5 * s(4 * t)
    pose = add(ba_body(t, 0.80, 2, 1.0), ba_scan(t, 4, 0.35), ba_jets(1, 0.10 * s(9 * t)), ba_fins(-0.05, 0.10, 2, t), {"Head": (0.02 + 0.10 * jaw, 0.12 * s(2 * t, 0.7), 0), "Jaw": (-0.12 - 0.42 * jaw, 0, 0)}, both({"PecR": (0, -0.45, 0)}))
    return pose, (0.12 * s(2 * t, 2), 0.9 + 0.3 * s(2 * t), 0.4 * s(t), -0.03 + 0.05 * s(2 * t, 1), 0.13 * s(2 * t, 3.6), 0.26 * s(t))


def ba_idle(t):  # hangs in the water and searches, head panning in steps like a security camera
    look = 0.55 * (smooth((t - 0.10) / 0.10) - smooth((t - 0.40) / 0.12) - smooth((t - 0.52) / 0.12) + smooth((t - 0.86) / 0.12))
    pose = add(ba_body(t, 0.26), ba_scan(t, 3), ba_jets(1, 0.04 * s(9 * t)), ba_fins(-0.12, 0.10, 2, t), {"Head": (0.03 * s(t), 0.55 * look, 0), "Body2": (0, -0.25 * look, 0), "Jaw": (-0.18 - 0.16 * bump(t, 0.40, 0.60), 0, 0)})
    return pose, (0, 0.30 * s(t), 0, 0.02 * s(t, 1), 0.45 * look, -0.10 * look)


def ba_sleep(t):  # switched off: nose in the sand, engines cold
    b = s(t)
    pose = add(SCAN_OFF, {"Head": (-0.06 + 0.02 * b, 0.10, 0), "Jaw": (0.0, 0, 0), "Body2": (-0.05, 0.10, 0), "Body3": (-0.07, 0.16, 0), "TailBase": (-0.06, 0.18, 0), "Tail": (0, 0.24 + 0.03 * b, 0)}, both({"PecR": (0, 0, -0.42)}))
    return pose, (0, -1.55 + 0.10 * b, 0, 0.03, 0, 0.13 + 0.01 * b)


def ba_attack(t):  # stop, aim, fire, then the teeth
    rest = ba_swim(0)
    aim = (add({"Head": (-0.10, 0, 0), "Jaw": (0, 0, 0), "Body2": (-0.22, 0, 0), "Body3": (-0.25, 0, 0), "TailBase": (-0.2, 0, 0), "Scan": (0, 0, 0)}, ba_jets(0.0), ba_fins(0.55)), (0, 1.2, 3.0, 0.16, 0, 0))
    kick = (add({"Head": (0.02, 0, 0), "Jaw": (-0.1, 0, 0), "Body2": (0.2, 0, 0), "Body3": (0.22, 0, 0), "TailBase": (0.2, 0, 0)}, ba_jets(1), ba_fins(0.25)), (0, 1.4, 3.7, 0.12, 0, 0))
    open_ = (add({"Head": (0.42, 0, 0), "Jaw": (-0.72, 0, 0), "Body2": (0, 0.2, 0), "Body3": (0, 0.3, 0)}, ba_jets(1), both({"PecR": (0, -0.6, 0)})), (0, 0.9, -3.4, 0.02, 0, 0))
    bite = (add({"Head": (-0.14, 0, 0), "Jaw": (0.06, 0, 0), "Body2": (0, -0.2, 0), "Body3": (0, -0.3, 0), "Tail": (0, -0.4, 0)}, ba_jets(1), both({"PecR": (0, -0.4, 0)})), (0, 0.4, -5.6, -0.08, 0, 0))
    pose, root = keys(t, (0, rest), (0.20, aim, ease_out), (0.27, aim), (0.31, kick, ease_out), (0.41, kick), (0.52, open_, ease_in), (0.565, bite, ease_in), (0.68, bite), (1, rest))
    pose["JetR"] = (2.92 + 0.12 * s(11 * t), 0, 0) if t < 0.14 or t > 0.42 else (0.0, 0, 0)
    pose["JetL"] = (2.92 - 0.12 * s(11 * t), 0, 0) if t < 0.14 or t > 0.42 else (0.0, 0, 0)
    fire = 0.285 < t < 0.425
    if fire:
        pose = add(pose, {"Laser": (2.98, 0, 0.0), "Head": (0.05 * s(16 * t), 0, 0)})
    k = ring(t, 0.565, 4, 4)
    return add(pose, {"Head": (0, 0.30 * k, 0), "Body2": (0, -0.20 * k, 0), "Jaw": (-0.08 * abs(k), 0, 0), "Scan": (0, 0.19 * ring(t, 0.7, 2, 1), 0)}), (root[0] + (0.12 * s(17 * t) if fire else 0), root[1], root[2], root[3], root[4] + 0.12 * k, root[5])


def ba_wake(t):  # boots up: eye on, eye test, engines cough twice
    a, z = ba_sleep(0), ba_idle(0)
    jerk = (add(a[0], {"Head": (0.18, -0.10, 0), "Jaw": (-0.25, 0, 0)}), (0, -1.0, 0, 0.05, 0, -0.10))
    pose, root = keys(t, (0, a), (0.10, a), (0.16, jerk, back_out), (0.44, jerk), (0.62, (z[0], (0, 1.8, 0, 0.16, 0, 0)), ease_out), (0.80, z), (1, z))
    pose["Scan"] = (-0.2 * (1 - smooth((t - 0.12) / 0.05)), 0.19 * math.sin(TAU * 2 * max(0.0, (t - 0.2) / 0.3)) if 0.2 < t < 0.5 else 0.0, 0)
    j = 1.0 if 0.40 < t < 0.44 or t > 0.52 else 0.0
    pose.update(ba_jets(j, 0.08 * s(11 * t) if j else 0))
    k = ring(t, 0.52, 5, 4)
    return add(pose, {"Body2": (0, 0.22 * k, 0), "Body3": (0, 0.3 * k, 0), "Tail": (0, 0.4 * k, 0), "Jaw": (-0.3 * bump(t, 0.52, 0.72), 0, 0)}), (*root[:4], root[4], root[5] + 0.18 * ring(t, 0.40, 5, 4))


guardian("Laser Barracuda", barracuda(), P_BARRA, paint_barracuda, clipset(
    "LaserBarracudaClips", (1.6, ba_swim), (0.7, ba_chase), (4.4, ba_idle), (4.4, ba_sleep), (1.2, ba_attack), (1.4, ba_wake), 0.67), 26,
    [Eye("Visor", 0, 1, 12, 3, "front", white=(62, 8, 24), pupil=(62, 8, 24), shine=None), Eye("Visor", 0, 1, 7, 3, "side", white=(62, 8, 24), pupil=(62, 8, 24), shine=None)], GRAVEYARD)


# ================================================================ ASTRO AXOLOTL: smiled so hard its helmet cracked
def feather(p0, p1, r0=0.75, r1=1.0, n=5):
    """a gill: a stem with fringes on both sides"""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    l = math.hypot(dx, dy)
    nx, ny = -dy / l, dx / l
    out = [stroke([p0, p1], 0.9, 0.6)]
    for k in range(n):
        q = 0.22 + 0.72 * k / (n - 1)
        c_ = (p0[0] + dx * q, p0[1] + dy * q)
        w = r0 + (r1 - r0) * q
        for sg in (-1, 1):
            out.append(stroke([c_, (c_[0] + sg * nx * w + dx / l * 0.55, c_[1] + sg * ny * w + dy / l * 0.55)], 0.5))
    return out


def axolotl():
    b = [
        cube("Chest", (0, 4.2, 0.6), (5.33, 4.0, 5.33), None, (0, 4.2, 1.0)),
        cube("Head", (0, 6.3, -5.6), (8.67, 4.67, 6.0), "Chest", (0, 5.6, -2.4)),
        cube("Jaw", (0, 3.55, -5.7), (8.0, 1.0, 5.33), "Head", (0, 3.9, -3.2)),
        flat("Bubble", "front", -5.6, [blob(0, 6.0, 12.6, 9.6, 2.7)], (0, 5.6, -2.4), 8.0, "Chest", glass=(170, 236, 255, 0.88)),
        flat("BubbleF", "front", -10.0, [blob(0, 6.0, 10.2, 7.4, 2.7)], (0, 5.6, -9.6), 0.9, "Bubble", glass=(190, 240, 255, 0.94)),
        flat("Crack", "front", -10.55, [stroke([(1.6, 8.3), (2.6, 7.4)], 0.42), stroke([(2.6, 7.4), (4.6, 7.9)], 0.4, 0.3), stroke([(2.6, 7.4), (2.2, 9.6)], 0.4, 0.3), stroke([(2.6, 7.4), (3.8, 5.9), (3.5, 4.8)], 0.42, 0.3), stroke([(3.3, 6.5), (4.8, 6.3)], 0.36, 0.3)], (2.6, 7.4, -10.4), 0.3, "BubbleF", glow=(150, 225, 255)),
        flat("Collar", "front", -1.75, [blob(0, 5.4, 8.2, 7.4, 2.6)], (0, 5.4, -1.6), 1.2, "Chest"),
        cube("Tank", (0, 7.3, 1.6), (4.0, 2.33, 4.67), "Chest", (0, 6.2, 1.6)),
        cube("Beacon", (0, 8.8, 2.8), (1.0, 0.8, 1.0), "Tank", (0, 8.4, 2.8), glow=(255, 190, 20), light=8),
        cube("Hips", (0, 4.1, 4.9), (4.33, 3.33, 4.33), "Chest", (0, 4.1, 3.1)),
        cube("Tail1", (0, 4.1, 8.4), (2.67, 2.67, 3.67), "Hips", (0, 4.1, 6.8)),
        flat("TailFin", "side", 0, [[(7.4, 5.2), (9.0, 7.0), (11.4, 7.9), (13.4, 7.2), (15.0, 5.2), (15.6, 3.6), (14.4, 2.2), (12.0, 1.6), (9.4, 1.9), (7.4, 3.0)]], (0, 4.1, 9.8), 0.67, "Tail1"),
        flat("Fin", "side", 0, [[(3.0, 5.6), (4.0, 7.1), (5.6, 7.5), (7.0, 6.9), (7.4, 5.4)]], (0, 5.6, 4.6), 0.5, "Hips"),
    ]
    for n, p0, p1, z in (("GillA", (3.8, 7.8), (8.0, 12.2), -4.2), ("GillB", (4.0, 6.3), (10.0, 7.7), -3.6), ("GillC", (3.8, 4.8), (8.8, 2.9), -3.2)):
        b += two(flat(n + "R", "front", z, feather(p0, p1), (*p0, z), 0.6, "Head"),
                 cube(n[:4] + "Tip" + n[4] + "R", (p1[0] + (p1[0] - p0[0]) * 0.06, p1[1] + (p1[1] - p0[1]) * 0.06, z), (1.33, 1.33, 1.33), n + "R", glow=(20, 220, 255), light=6 if n == "GillB" else 0))
    foot = lambda x, z: [ball(x, z, 1.05), stroke([(x, z), (x - 0.9, z - 1.7)], 0.7), stroke([(x, z), (x + 0.2, z - 2.0)], 0.7), stroke([(x, z), (x + 1.3, z - 1.5)], 0.7)]
    for n, x, z, par in (("F", 3.6, -0.9, "Chest"), ("B", 3.1, 5.4, "Hips")):
        b += two(cube(f"Leg{n}R", (x, 1.95, z), (1.67, 3.0, 1.67), par, (x - 0.4, 3.1, z)),
                 flat(f"Paw{n}R", "top", 0.4, foot(x, z - 0.2), (x, 0.6, z), 0.8, f"Leg{n}R"))
    return b


def paint_axolotl(c, box, P):
    b = P["_b"][box]
    pk, hi, dk, bel, lime = P["top"], P["hi"], P["back"], P["belly"], P["spot"]

    def flesh(x, y, z, i, j):
        if noise(abs(x), y, z, 1.7, 8) > 0.74:
            return hi
        return pk
    if box in ("Chest", "Hips", "Tail1"):
        skin(c, b, flesh)
        if c.face == "bottom":
            c.fill(bel)
        elif c.face != "top":
            c.rect(0, c.h - 4, c.w, 4, bel)
            for i in range(0, c.w, 2):
                c.put(i, c.h - 5, mix(pk, bel, 0.5))
        if box == "Chest":  # the harness
            if c.side:
                c.rect(5, 0, 3, c.h, P["strap"])
                c.rect(6, 0, 1, c.h, P["strap2"])
                c.rect(4, 5, 5, 4, P["steel"])
                c.rect(5, 6, 3, 2, (255, 200, 40), True)
            elif c.face in ("top", "bottom"):
                c.rect(0, 5, c.w, 3, P["strap"])
                c.rect(0, 6, c.w, 1, P["strap2"])
        else:
            for i in range(2, c.w, 4):
                if c.side:
                    c.rect(i, 3 + (i // 4) % 2, 2, 2, lime, True)
    elif box == "Head":
        skin(c, b, flesh)
        if c.face == "bottom":
            c.fill(P["mouth"])
        if c.face == "top":
            for i, j in ((4, 9), (7, 12), (12, 13), (18, 13), (21, 9), (12, 4)):
                c.rect(i, j, 2, 2, lime, True)
        if c.face == "front":
            c.rect(0, 0, c.w, 1, hi)
            for i, j in ((3, 11), (5, 12)):  # cheeks
                c.rect(i - 2, j - 1, 3, 2, P["blush"])
                c.rect(c.w - i - 1, j - 1, 3, 2, P["blush"])
            c.rect(3, 12, c.w - 6, 1, P["mouth"])
            c.put(2, 11, P["mouth"]), c.put(c.w - 3, 11, P["mouth"])
            c.put(1, 10, P["mouth"]), c.put(c.w - 2, 10, P["mouth"])
            c.rect(3, 13, c.w - 6, 1, P["mouth"])
            c.put(11, 9, dk), c.put(14, 9, dk)

            def shine():
                for x0, d in ((0, 1), (c.w - 1, -1)):  # wet, shiny, delighted
                    for i, j, col in ((3, 4, (255, 255, 255)), (4, 4, (255, 255, 255)), (3, 5, (255, 255, 255)), (4, 5, (255, 255, 255)), (1, 7, (90, 200, 255)), (2, 8, (90, 200, 255)), (3, 8, (90, 200, 255)), (4, 7, (90, 200, 255))):
                        c.put(x0 + d * i, j, col, True)
                    for i, j in ((5, 3), (5, 8)):
                        c.put(x0 + d * i, j, pk)
                c.put(11, 2, pk), c.put(14, 2, pk), c.put(11, 5, pk), c.put(14, 5, pk)
            after_eyes(c, shine)
        if c.side:
            c.rect(0, 12, 10, 1, P["mouth"])
            c.rect(0, 13, c.w, 1, bel)
            c.rect(12, 5, 2, 2, lime, True)
            c.rect(14, 9, 2, 2, lime, True)
            after_eyes(c, lambda: [c.put(i, j, col, True) for i, j, col in ((1, 4, (255, 255, 255)), (2, 4, (255, 255, 255)), (1, 5, (255, 255, 255)), (2, 8, (90, 200, 255)), (3, 7, (90, 200, 255)))])
    elif box == "Jaw":
        c.fill(bel)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(6, 2, c.w - 12, c.h - 4, P["tongue"])
    elif box == "Collar":
        c.fill(P["steel"])
        rim(c, b, P["gold"], False, 2, P["gold2"])
    elif box == "Tank":
        c.fill(P["white"])
        if c.face == "top":
            c.rect(1, 0, 4, c.h, P["strap2"]), c.rect(c.w - 5, 0, 4, c.h, P["strap2"])
            c.rect(2, 0, 1, c.h, (190, 246, 255)), c.rect(c.w - 4, 0, 1, c.h, (190, 246, 255))
            c.stripes(P["steel"], 6, 1, start=2, vertical=False)
        elif c.side:
            c.rect(0, 1, c.w, 4, P["strap2"])
            c.rect(0, 1, c.w, 1, (190, 246, 255))
            c.stripes(P["steel"], 6, 1, start=2)
        elif c.face == "back":
            for x0 in (1, c.w - 5):
                c.rect(x0, 1, 4, 4, P["steel"])
                c.rect(x0 + 1, 2, 2, 2, dk)
    elif box.startswith("Gill"):
        jx, jy = b.joint[0], b.joint[1]
        skin(c, b, lambda x, y, z, i, j: ramp([pk, P["gill"], P["gill2"], P["gill3"]], math.hypot(x - jx, y - jy) / 6.4))
    elif box in ("TailFin", "Fin"):
        def f(x, y, z, i, j):
            if box == "TailFin" and abs(y - 4.1) < 0.9 - max(0, z - 12) * 0.35:
                return pk if abs(y - 4.1) < 0.5 else mix(pk, P["gill"], 0.4)
            ray = int((z * 1.2 + abs(y - 4.1) * 0.9)) % 2
            return mix(P["gill"], P["gill2"], 0.25 + 0.5 * ray)
        skin(c, b, f)
        rim(c, b, P["gill3"], True)
        if box == "TailFin":
            for u in (10.0, 11.8, 13.4):
                skin(c, b, lambda x, y, z, i, j: (lime, True) if math.hypot(z - u, y - 5.9 + (u - 10) * 0.12) < 0.36 or math.hypot(z - u, y - 2.7) < 0.36 else None)
    else:  # legs and paws
        skin(c, b, flesh)
        if box.startswith("Paw"):
            rim(c, b, hi)
        elif c.face not in ("top", "bottom"):
            c.rect(0, 3, c.w, 2, P["strap"])


P_AXO = pal((255, 128, 190), (206, 66, 146), (255, 206, 226), (255, 164, 212), spot=(110, 255, 90), blush=(255, 84, 156), mouth=(130, 24, 84), tongue=(255, 90, 130), gill=(236, 48, 160), gill2=(166, 32, 190), gill3=(120, 90, 255),
            strap=(52, 50, 92), strap2=(60, 200, 236), steel=(150, 158, 190), gold=(255, 170, 40), gold2=(206, 110, 30), white=(238, 242, 252), lid=(236, 100, 170))


def ax_gills(t, open_=0.0, amp=0.16, f=1, back=0.35):
    p = {}
    for k, n in enumerate("ABC"):
        for q, sg in (("L", -1), ("R", 1)):
            w = amp * s(f * t, -0.8 * k)
            p[f"Gill{n}{q}"] = (0, sg * -(back + 0.7 * w), sg * ((0.35, 0.0, -0.30)[k] * open_ + w))
    return p


def ax_legs(t, step=0.55, f=1, out=0.35):
    p = {}
    for n, q, ph in (("F", "R", 0), ("B", "L", 0.6), ("F", "L", PI), ("B", "R", PI + 0.6)):
        sg = 1 if q == "R" else -1
        a, up = s(f * t, ph), max(0.0, math.cos(TAU * f * t + ph))
        p[f"Leg{n}{q}"] = (step * a, 0, sg * (out + 0.20 * up))
        p[f"Paw{n}{q}"] = (-step * a * 0.7 - 0.5 * up, 0, -sg * out * 0.8)
    return p


def ax_tail(t, amp, f=1, ph=0.0):
    return swish(f * t, ["Hips", "Tail1", "TailFin"], amp, lag=0.9, grow=0.9, ph=ph)


def ax_swim(t):  # a happy space waddle
    pose = add(ax_tail(t, 0.55), ax_legs(t, 0.65), ax_gills(t, 0.15, 0.20, 2), {"Head": (0.05 * s(2 * t), 0.12 * s(t, 0.8), 0.08 * s(t)), "Bubble": (0.02 * s(2 * t, -0.8), 0, 0.04 * s(t, -0.7)), "Jaw": (-0.10 - 0.06 * s(2 * t), 0, 0), "Fin": (0, 0, 0.15 * s(t, -1)), "Beacon": (0, 0, 0)})
    return pose, (0.2 * s(t), 0.35 * abs(s(t, 0.4)), 0, 0.03 * s(2 * t), 0.10 * s(t, 3.7), 0.08 * s(t, 0.6))


def ax_chase(t):  # gallops, tongue-out happy, gills streaming back
    g = s(t)
    legs = {}
    for n, ph in (("F", 0.0), ("B", 2.4)):
        for q, sg in (("L", -1), ("R", 1)):
            a = s(t, ph + 0.25 * sg)
            legs[f"Leg{n}{q}"] = (1.05 * a, 0, sg * 0.30)
            legs[f"Paw{n}{q}"] = (-0.6 * a, 0, 0)
    pose = add(ax_tail(t, 0.30, 2), legs, ax_gills(t, -0.10, 0.28, 2, 0.95), {"Head": (0.16 * s(t, 2.2), 0.06 * s(2 * t), 0.05 * s(t)), "Bubble": (0.05 * s(t, 1.4), 0, 0), "Jaw": (-0.42 - 0.12 * s(2 * t), 0, 0), "Hips": (0.22 * s(t, 1.8), 0, 0), "Tail1": (0.20 * s(t, 1.0), 0, 0), "TailFin": (0.22 * s(t, 0.2), 0, 0)})
    return pose, (0, 1.4 + 1.2 * s(t, 0.6), 0.5 * s(t, 2), 0.17 * g, 0.05 * s(2 * t), 0.05 * s(t, 1))


def ax_idle(t):
    k = bump(t, 0.46, 0.80)  # wiggles all six gills at you
    pose = add(ax_tail(t, 0.32), ax_gills(t, 0.1 + 0.9 * k, 0.10, 2, 0.35 - 0.5 * k), {"Head": (0.10 * k, 0.32 * s(t, -0.2), 0.16 * s(t, 0.6) * (1 - k)), "Bubble": (0.03 * s(t), 0, 0.05 * s(t, 0.2)), "Jaw": (-0.08 - 0.34 * k, 0, 0), "Fin": (0, 0, 0.12 * s(t))},
               both({"LegFR": (0.05 * s(t), 0, 0.35), "PawFR": (0, 0, -0.28), "LegBR": (0, 0, 0.35), "PawBR": (0, 0, -0.28)}))
    if k > 0:
        w = 0.35 * k * s(12 * t)
        pose = add(pose, both({"GillAR": (0, 0, w), "GillBR": (0, 0, -w), "GillCR": (0, 0, w)}))
    return pose, (0, 0.10 * s(2 * t) + 0.25 * k, 0, 0.05 * k, 0.05 * s(t), 0.02 * s(t))


def ax_sleep(t):  # curled up like a cat round its own tail
    b = s(t)
    pose = add(ax_gills(t, -0.55, 0.04, 1, 0.55), {"Head": (-0.10 + 0.03 * b, 0.30, 0.10), "Bubble": (0.0, 0.16, 0), "Jaw": (-0.03, 0, 0), "Hips": (0, 0.60, 0), "Tail1": (-0.05, 0.80, 0), "TailFin": (0, 0.75 + 0.04 * b, 0), "Fin": (0, 0, 0.2)},
               both({"LegFR": (0.5, 0, 1.05), "PawFR": (-0.3, 0, -0.9), "LegBR": (-0.4, 0, 1.0), "PawBR": (0.3, 0, -0.9)}))
    return pose, (0, -1.75 + 0.12 * b, 0, 0.02 * b, 0, 0.02)


def ax_attack(t):  # wiggles its rear like a cat, then pounces with a mouth much bigger than expected
    rest = ax_swim(0)
    legs = both({"LegFR": (0.7, 0, 0.5), "PawFR": (-0.4, 0, -0.3), "LegBR": (-0.35, 0, 0.45), "PawBR": (0.3, 0, -0.3)})
    crouch = (add(ax_gills(0, 0.9, 0, 1, -0.05), legs, {"Head": (0.12, 0, 0), "Jaw": (-0.05, 0, 0), "Hips": (0.30, 0, 0), "Tail1": (0.35, 0, 0), "TailFin": (0.35, 0, 0)}), (0, -0.9, 2.6, -0.16, 0, 0))
    leap = (add(ax_gills(0, 0.2, 0, 1, 1.0), both({"LegFR": (1.35, 0, 0.35), "PawFR": (0.5, 0, 0), "LegBR": (-1.2, 0, 0.3), "PawBR": (-0.6, 0, 0)}), {"Head": (0.45, 0, 0), "Jaw": (-0.95, 0, 0), "Hips": (-0.15, 0, 0), "Tail1": (-0.1, 0, 0)}), (0, 3.4, -3.0, 0.16, 0, 0))
    snap = (add(ax_gills(0, 1.0, 0, 1, 0.1), legs, {"Head": (-0.16, 0, 0), "Jaw": (0.04, 0, 0), "Hips": (0.2, 0, 0), "Tail1": (0.3, 0, 0), "TailFin": (0.3, 0, 0)}), (0, 0.2, -5.4, -0.10, 0, 0))
    pose, root = keys(t, (0, rest), (0.18, crouch, ease_out), (0.34, crouch), (0.46, leap, ease_out), (0.53, snap, ease_in), (0.64, snap), (1, rest))
    w = tremble(t, 0.16, 0.38, 12.0, 1.0)
    k = ring(t, 0.53, 4, 3.5)
    pose = add(pose, {"Hips": (0, 0.28 * w, 0.10 * w), "Tail1": (0, -0.3 * w, 0), "TailFin": (0, 0.4 * w, 0), "Head": (0, 0.22 * k, 0.12 * k), "Bubble": (0.10 * k, 0, 0.12 * k)}, both({"GillAR": (0, 0, 0.35 * k), "GillBR": (0, 0, -0.4 * k), "GillCR": (0, 0, 0.35 * k)}))
    return pose, root


def ax_wake(t):
    a, z = ax_sleep(0), ax_idle(0)
    peek = (add(a[0], {"Head": (0.22, -0.55, -0.1), "Bubble": (0, -0.3, 0)}, both({"GillAR": (0, 0.6, 0.6), "GillBR": (0, 0.6, 0), "GillCR": (0, 0.6, -0.5)})), (0, -1.4, 0, 0.05, 0, 0))
    hop = (add(ax_gills(0, 1.2, 0, 1, -0.2), {"Head": (0.30, 0, 0), "Jaw": (-0.6, 0, 0), "Hips": (0.1, 0, 0), "TailFin": (0.4, 0, 0)}, both({"LegFR": (0.9, 0, 0.8), "LegBR": (-0.9, 0, 0.8), "PawFR": (0.5, 0, 0), "PawBR": (-0.4, 0, 0)})), (0, 3.6, 0, 0.14, 0, 0))
    pose, root = keys(t, (0, a), (0.10, a), (0.18, peek, back_out), (0.32, peek), (0.48, hop, ease_out), (0.64, z, ease_in), (1, z))
    k = ring(t, 0.62, 4, 3.5)
    return add(pose, {"Bubble": (0.08 * k, 0, 0.14 * k), "Head": (-0.12 * abs(k), 0, 0.10 * k), "TailFin": (0, 0.5 * k, 0)}, both({"GillAR": (0, 0, 0.45 * k), "GillBR": (0, 0, -0.4 * k), "GillCR": (0, 0, 0.45 * k)})), root


guardian("Astro Axolotl", axolotl(), P_AXO, paint_axolotl, clipset(
    "AstroAxolotlClips", (1.4, ax_swim), (0.73333, ax_chase), (4.0, ax_idle), (4.4, ax_sleep), (1.1, ax_attack), (1.4, ax_wake), 0.58), 22,
    [*wrap("Head", 0, 3, 5, 6, 6, 2, white=(20, 12, 40), pupil=(20, 12, 40), shine=None), Eye("Head", 11, 2, 4, 4, "front", white=(120, 255, 90), pupil=(20, 12, 40), shine=(255, 255, 255), pupil_at=(1, 1))], GRAVEYARD)


# ================================================================ PLANET WHALE: somebody lives on its back
def planet_whale():
    zc = 0.8
    b = [
        cube("Body", (0, 4.4, 0.6), (11.0, 5.33, 12.0)),
        cube("Head", (0, 4.9, -8.2), (10.33, 4.67, 6.67), "Body", (0, 5.0, -4.8)),
        cube("Jaw", (0, 1.95, -8.5), (11.33, 2.33, 8.33), "Body", (0, 2.6, -4.8)),
        flat("Baleen", "front", -11.2, [rect(x, x + 0.67, 1.5, 3.2) for x in [-4.67 + 1.33 * k for k in range(7)]] + [rect(-5.0, 4.0 + 1.0, 2.6, 3.2)], (0, 2.9, -11.2), 0.5, "Head"),
        flat("Planet1", "top", 8.1, [blob(0, zc, 12.6, 13.2, 2.3)], (0, 6.8, zc), 2.67, "Body"),
        flat("Planet2", "top", 10.2, [blob(0, zc, 10.2, 10.8, 2.2)], (0, 9.4, zc), 1.67, "Planet1"),
        flat("Planet3", "top", 11.4, [blob(0, zc, 6.6, 7.2, 2.2)], (0, 11.0, zc), 0.9, "Planet2"),
        flat("MountA", "side", -1.9, [[(-0.8, 11.0), (0.6, 13.4), (1.1, 13.2), (2.4, 16.2), (3.0, 16.4), (4.0, 14.0), (4.5, 14.2), (5.8, 11.0)]], (-1.9, 11.2, 2.4), 2.33, "Planet3"),
        flat("Volcano", "front", 2.0, [[(0.6, 11.2), (1.9, 14.0), (3.1, 14.0), (4.6, 11.2)]], (2.5, 11.2, 2.0), 2.33, "Planet3"),
        cube("Lava", (2.5, 14.15, 2.0), (1.0, 0.6, 1.0), "Volcano", glow=(255, 90, 20), light=8),
        flat("Town", "front", -2.2, [rect(-2.4, 2.8, 11.4, 11.9), rect(-0.6, 1.1, 11.4, 13.0), [(-1.0, 13.0), (0.25, 14.2), (1.5, 13.0)], ball(-1.8, 13.2, 0.75), rect(-2.0, -1.65, 11.6, 13.0), ball(2.4, 12.9, 0.62), rect(2.2, 2.6, 11.6, 13.0)], (0, 11.8, -2.2), 0.9, "Planet3"),
        flat("CloudA", "top", 10.3, [ball(-6.2, -1.6, 1.4), ball(-5.6, 0.0, 1.7), ball(-6.3, 1.5, 1.2)], (0, 10.3, zc), 0.9, "Planet1"),
        flat("CloudB", "top", 11.0, [ball(4.7, 3.6, 1.5), ball(3.4, 5.0, 1.4), ball(5.6, 2.2, 1.1)], (0, 11.0, zc), 0.9, "Planet1"),
        flat("Ring", "top", 9.7, [ball(0, zc, 10.3, 7.7)], (0, 9.7, zc), 0.5, "Planet1"),
        cube("Stalk1", (0, 9.0, -9.6), (0.6, 4.0, 0.6), "Head", (0, 7.1, -9.6), glow=(20, 200, 255)),
        cube("Stalk2", (0, 11.0, -11.4), (0.5, 0.5, 4.0), "Stalk1", (0, 11.0, -9.6), glow=(20, 200, 255)),
        cube("Moon", (0, 10.9, -14.4), (3.33, 3.33, 3.0), "Stalk2", (0, 11.0, -13.2)),
        cube("Tail1", (0, 4.6, 8.7), (7.0, 4.0, 5.0), "Body", (0, 4.6, 6.4)),
        cube("Tail2", (0, 4.8, 12.6), (4.0, 2.67, 4.0), "Tail1", (0, 4.8, 10.9)),
        flat("Fluke", "top", 4.9, [[(-1.2, 13.6), (1.2, 13.6), (3.6, 14.4), (7.0, 16.8), (7.4, 18.4), (4.4, 17.4), (1.4, 17.0), (0.0, 16.0), (-1.4, 17.0), (-4.4, 17.4), (-7.4, 18.4), (-7.0, 16.8), (-3.6, 14.4)]], (0, 4.9, 14.0), 0.8, "Tail2"),
    ]
    dots = [ball(-4.2, 5.6, 0.5), ball(-2.7, 5.0, 0.36), ball(-1.2, 5.5, 0.5), ball(0.4, 4.9, 0.36), ball(2.0, 5.4, 0.5), ball(3.6, 4.9, 0.36), ball(5.2, 5.3, 0.5)]
    b += two(flat("StarsR", "side", 5.5, dots, (5.5, 5.2, 0), 0.3, "Body", glow=(255, 60, 200)),
             cube("Flip1R", (7.6, 2.8, -2.0), (4.67, 1.0, 3.67), "Body", (5.4, 2.8, -2.0)),
             flat("Flip2R", "top", 2.8, [[(9.4, -3.8), (12.0, -3.0), (14.4, -0.6), (15.4, 2.2), (14.6, 2.4), (12.6, 0.8), (9.4, -0.2)]], (9.7, 2.8, -2.0), 0.7, "Flip1R"))
    return b


def earth(x, z, y, P):
    """seas, beaches, fields, woods and an ice cap"""
    n = noise(x + 30, y * 0.6, z, 2.7, 21) + 0.18 * (noise(x, y, z, 1.1, 5) - 0.5)
    if n < 0.47:
        return P["sea"] if n < 0.40 else P["sea2"]
    return P["sand"] if n < 0.505 else P["land"] if n < 0.62 else P["wood"]


def paint_whale(c, box, P):
    b = P["_b"][box]
    top, bk, bel, hi = P["top"], P["back"], P["belly"], P["hi"]

    def hide(x, y, z, i, j):
        n = noise(abs(x), y, z, 2.6, 11)
        if rnd3(round(x * 3), round(y * 3), round(z * 3), 77) > 0.975:
            return P["star"], True
        return mix(top, hi, 0.35) if n > 0.66 else mix(top, bk, 0.5) if n < 0.34 else top
    if box in ("Body", "Head", "Tail1", "Tail2"):
        skin(c, b, hide)
        if c.face == "bottom":
            c.fill(bel)
            c.stripes(P["groove"], 3, 1, start=1)
        elif c.face != "top":
            h = {"Body": 5, "Head": 3, "Tail1": 3, "Tail2": 2}[box]
            c.rect(0, c.h - h, c.w, h, bel)
            for i in range(0, c.w, 2):
                c.put(i, c.h - h - 1, mix(top, bel, 0.45))
            if box == "Body":
                c.stripes(P["groove"], 3, 1, start=c.h - 4, vertical=False, wobble=False)
            c.rect(0, 0, c.w, 1, hi)
        if box == "Head":
            if c.face == "front":
                c.rect(0, 0, c.w, 1, hi)
                c.rect(0, c.h - 2, c.w, 2, P["lip"])
                c.rect(13, 4, 1, 2, bk), c.rect(17, 4, 1, 2, bk)
                c.rect(8, 9, 2, 1, P["blush"]), c.rect(c.w - 10, 9, 2, 1, P["blush"])
            if c.side:
                c.rect(0, c.h - 2, c.w, 2, P["lip"])
                c.rect(6, 9, 3, 1, P["blush"])
            if c.face == "bottom":
                c.fill(P["mouth"])
    elif box == "Jaw":
        c.fill(bel)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 6, 4, 12, c.h - 6, P["tongue"])
            c.rect(c.w // 2 - 1, 5, 1, c.h - 9, mul(P["tongue"], 0.8))
            c.rect(0, 0, c.w, 2, P["lip"]), c.col(0, P["lip"]), c.col(-1, P["lip"])
        elif c.face == "front":
            c.stripes(P["groove"], 3, 1, start=1, j0=2)
            c.row(0, P["lip"])
        elif c.side:
            c.stripes(P["groove"], 3, 1, start=3, vertical=False)
            c.row(0, P["lip"])
        elif c.face == "bottom":
            c.stripes(P["groove"], 3, 1, start=1)
    elif box == "Baleen":
        skin(c, b, lambda x, y, z, i, j: P["bone"] if y < 2.7 else P["lip"])
    elif box.startswith("Planet"):
        ice = {"Planet1": -9, "Planet2": -9, "Planet3": -9}[box]
        edge = {"Planet1": (12.6, 13.2), "Planet2": (10.2, 10.8), "Planet3": (6.6, 7.2)}[box]

        def f(x, y, z, i, j):
            if c.face == "bottom":
                return P["rock"]
            return earth(x, z, y, P)
        skin(c, b, f)
        if box == "Planet3":
            skin(c, b, lambda x, y, z, i, j: P["land"] if noise(x, 0, z, 1.0, 3) > 0.3 else P["wood"])
    elif box == "MountA":
        def f(x, y, z, i, j):
            snow = 13.9 + 0.5 * math.sin(z * 5)
            if y > snow:
                return P["snow"] if z < 2.8 else P["snow2"]
            return P["rock"] if (z < 2.6) != (y < 12.4 and z > 0.9) else P["rock2"]
        skin(c, b, f)
    elif box == "Volcano":
        def f(x, y, z, i, j):
            if y > 13.3 or abs(x - 2.2 - 0.25 * math.sin(y * 4)) < 0.2:
                return P["lava"], True
            return P["rock3"] if x > 2.7 else P["rock4"]
        skin(c, b, f)
    elif box == "Town":
        def f(x, y, z, i, j):
            if y < 11.9:
                return P["land"]
            if -0.8 < x < 1.3 and y < 13.0:
                return (P["window"], True) if (0.0 < x < 0.6 and 12.1 < y < 12.75) else P["wall"]
            if -1.2 < x < 1.6:
                return P["roof"]
            return P["wood"] if y > 12.4 else P["trunk"]
        skin(c, b, f)
    elif box.startswith("Cloud"):
        skin(c, b, lambda x, y, z, i, j: P["snow"])
        rim(c, b, P["snow2"])
    elif box == "Ring":
        def f(x, y, z, i, j):
            r = math.hypot(x, z - 0.8)
            k = int((r - 7.7) / 0.44)
            return (P["r1"], P["r2"], P["r2"], P["r3"], P["r4"], P["r1"])[max(0, min(5, k))], True
        skin(c, b, f)
    elif box == "Moon":
        c.fill(P["moon"])
        for u, v, r in ((2, 7, 1), (7, 1, 1), (5, 4, 0)):
            if c.face != "front":
                c.rect(u, v, 2 + r // 2, 2, P["moon2"])
        if c.face == "front":
            c.row(0, (255, 255, 246))
            c.rect(1, 1, 2, 1, P["moon2"]), c.rect(8, 8, 1, 1, P["moon2"])
            c.rect(3, 7, 4, 1, P["face"]), c.put(2, 6, P["face"]), c.put(7, 6, P["face"])
            c.put(1, 5, P["blush"]), c.put(8, 5, P["blush"])
    else:  # flippers and fluke
        def f(x, y, z, i, j):
            k = (abs(x) - 5) / 10 if box != "Fluke" else abs(x) / 7.4
            return ramp([top, top, mix(top, P["tip"], 0.6), P["tip"]], k + dith(i, j, 0.12))
        skin(c, b, f)
        if b.mask:
            rim(c, b, P["tip"], True)
        if c.face == "bottom":
            skin(c, b, lambda x, y, z, i, j: mix(bel, P["tip"], max(0, min(1, abs(x) / 15))))


P_WHALE = pal((70, 74, 206), (40, 34, 140), (204, 214, 255), (120, 140, 255), groove=(150, 160, 236), lip=(44, 30, 110), mouth=(150, 30, 100), tongue=(255, 110, 160), bone=(250, 246, 255), star=(150, 230, 255), blush=(255, 120, 190),
              sea=(24, 120, 236), sea2=(50, 190, 250), sand=(250, 226, 140), land=(110, 220, 70), wood=(36, 160, 70), rock=(128, 104, 150), rock2=(92, 72, 122), rock3=(96, 62, 82), rock4=(140, 92, 96), lava=(255, 110, 30), snow=(255, 255, 255), snow2=(206, 224, 250),
              wall=(255, 240, 210), roof=(236, 60, 70), window=(255, 206, 60), trunk=(120, 74, 50), r1=(255, 90, 200), r2=(255, 200, 90), r3=(90, 40, 150), r4=(130, 230, 255), moon=(250, 240, 190), moon2=(212, 194, 140), face=(110, 80, 90), tip=(60, 220, 255), lid=(44, 40, 150))


def wh_tail(t, amp, f=1, ph=0.0):
    return swish(f * t, ["Tail1", "Tail2", "Fluke"], amp, lag=0.8, grow=1.0, axis=0, ph=ph)


def wh_flips(up, amp=0.0, f=1, t=0.0, sweep=0.0):
    return both({"Flip1R": (0.12 * amp * s(f * t, 1.2), -sweep, up + amp * s(f * t)), "Flip2R": (0, -0.5 * sweep, 0.5 * up + 1.1 * amp * s(f * t, -0.9))})


def wh_world(t, f=1, a=1.0):
    """weather on the planet: the ring rocks, the clouds drift"""
    return {"Ring": (0.16 + 0.06 * a * s(f * t), 0.0, 0.24 + 0.07 * a * s(f * t, 1.6)), "CloudA": (0, 0.55 * s(t), 0), "CloudB": (0, 0.50 * s(t, 2.2), 0), "Planet1": (0, 0, 0.02 * a * s(f * t, -0.6))}


def wh_moon(t, lean=0.0, a=0.12, f=1, side=0.0):
    return {"Stalk1": (lean + a * s(f * t, -0.6), 0, side + 0.8 * a * s(f * t, 0.6)), "Stalk2": (0.12 - lean * 0.6 + 1.3 * a * s(f * t, -1.4), -side * 1.2, 0), "Moon": (-0.12 - lean * 0.4 - 1.2 * a * s(f * t, -2.0), 0, -side + a * s(f * t, 1))}


def wh_swim(t):  # a whole world going by
    pose = add(wh_tail(t, 0.42), wh_flips(-0.12, 0.32, 1, t, 0.15), wh_world(t), wh_moon(t), {"Head": (0.05 * s(t, 1.0), 0, 0), "Jaw": (-0.06 - 0.04 * s(t), 0, 0)})
    return pose, (0, 0.55 * s(t, -0.4), 0, 0.055 * s(t, 1.1), 0, 0.03 * s(t, 2))


def wh_chase(t):
    pose = add(wh_tail(t, 0.70, 2), wh_flips(-0.05, 0.50, 2, t, 0.45), wh_world(t, 2, 2.2), wh_moon(t, 0.55, 0.20, 2), {"Head": (0.18 + 0.10 * s(2 * t, 1.0), 0.06 * s(t), 0), "Jaw": (-0.46 - 0.16 * s(2 * t), 0, 0)})
    return pose, (0.3 * s(t), 1.2 + 0.7 * s(2 * t, -0.4), 0, 0.08 * s(2 * t, 1.1), 0.05 * s(t, 1), 0.08 * s(t, 2))


def wh_idle(t):  # follows its own moon with its nose
    a = s(t)
    pose = add(wh_tail(t, 0.22), wh_flips(-0.18, 0.16, 1, t), wh_world(t), wh_moon(t, 0.0, 0.08, 2, 0.45 * a), {"Head": (0.05 * s(2 * t), -0.24 * s(t, -0.5), 0.05 * s(t, -0.5)), "Jaw": (-0.05 - 0.12 * bump(t, 0.4, 0.7), 0, 0)})
    return pose, (0, 0.30 * s(t, 0.6), 0, 0.03 * s(t), -0.06 * s(t, -0.8), 0.02 * s(t))


def wh_sleep(t):  # beached on the stars; the moon hangs over its nose like a night light
    b = s(t)
    pose = add(wh_tail(0, 0), wh_flips(-0.28, 0.02, 1, t, 0.35), wh_world(t, 1, 0.4), {"Stalk1": (0.10 + 0.03 * b, 0, 0.10), "Stalk2": (-0.75, 0, 0), "Moon": (0.60 + 0.05 * s(t, -1), 0, 0.12), "Head": (-0.05 + 0.03 * b, 0, 0), "Jaw": (0, 0, 0),
                                                                      "Tail1": (0.06, 0.12, 0), "Tail2": (0.08, 0.18, 0), "Fluke": (0.10, 0.1, 0)})
    return pose, (0, -0.85 + 0.16 * b, 0, 0.012 * b, 0, 0.02)


def wh_attack(t):  # swallows the sea, and you with it
    rest = wh_swim(0)
    w = {"Ring": (0.16, 0, 0.24)}
    rear = (add(w, wh_flips(-0.55, 0, 1, 0, 0.1), wh_moon(0, 0.5, 0), {"Head": (-0.10, 0, 0), "Jaw": (0.04, 0, 0), "Tail1": (0.30, 0, 0), "Tail2": (0.35, 0, 0), "Fluke": (0.4, 0, 0)}), (0, 1.0, 3.4, -0.16, 0, 0))
    gape = (add({"Ring": (0.45, 0, 0.24)}, wh_flips(0.62, 0, 1, 0, 0.3), wh_moon(0, 1.0, 0), {"Head": (0.62, 0, 0), "Jaw": (-0.78, 0, 0), "Tail1": (-0.25, 0, 0), "Tail2": (-0.35, 0, 0), "Fluke": (-0.5, 0, 0)}), (0, 3.0, -2.4, 0.16, 0, 0))
    gulp = (add({"Ring": (-0.10, 0, 0.24)}, wh_flips(-0.35, 0, 1, 0, 0.8), wh_moon(0, -0.45, 0), {"Head": (-0.14, 0, 0), "Jaw": (0.03, 0, 0), "Tail1": (0.2, 0, 0), "Tail2": (0.3, 0, 0), "Fluke": (0.4, 0, 0)}), (0, 0.4, -5.6, -0.12, 0, 0))
    pose, root = keys(t, (0, rest), (0.22, rear, ease_out), (0.30, rear), (0.46, gape, ease_out), (0.50, gape), (0.57, gulp, ease_in), (0.68, gulp), (1, rest))
    k = ring(t, 0.57, 3.5, 3.2)
    return add(pose, {"Ring": (0.35 * k, 0, 0.25 * ring(t, 0.59, 3, 3)), "Stalk1": (0.4 * k, 0, 0), "Moon": (-0.5 * k, 0, 0.3 * k), "CloudA": (0, 0.6 * k, 0), "CloudB": (0, -0.6 * k, 0), "Fluke": (0.3 * k, 0, 0)}), root


def wh_wake(t):  # the moon knocks twice on its nose
    a, z = wh_sleep(0), wh_idle(0)
    up = (add({"Ring": (0.30, 0, 0.24)}, wh_flips(0.45, 0), wh_moon(0, 0.5, 0), {"Head": (0.36, 0, 0), "Jaw": (-0.5, 0, 0), "Tail1": (-0.15, 0, 0), "Tail2": (-0.3, 0, 0), "Fluke": (-0.35, 0, 0)}), (0, 3.0, 0, 0.14, 0, 0))
    pose, root = keys(t, (0, a), (0.36, a), (0.54, up, ease_out), (0.62, up), (0.80, z), (1, z))
    knock = -bump(t, 0.04, 0.16) - bump(t, 0.18, 0.30)
    k = ring(t, 0.54, 3, 3)
    return add(pose, {"Stalk2": (0.55 * knock, 0, 0), "Moon": (0.2 * knock, 0, 0), "Head": (0.05 * knock, 0, 0), "Ring": (0.3 * k, 0, 0.3 * ring(t, 0.5, 3, 3)), "Stalk1": (0.35 * k, 0, 0)}), root


guardian("Planet Whale", planet_whale(), P_WHALE, paint_whale, clipset(
    "PlanetWhaleClips", (2.6, wh_swim), (1.2, wh_chase), (4.6, wh_idle), (5.0, wh_sleep), (1.3, wh_attack), (1.6, wh_wake), 0.73), 30,
    [*wrap("Head", 0, 4, 5, 5, 4, 2, white=(255, 255, 255), pupil=(26, 14, 60), ring=(40, 30, 130)), Eye("Moon", 2, 3, 2, 2, "front", white=(110, 80, 90), pupil=(110, 80, 90), shine=None)], EDGE)


# ================================================================ COMET MARLIN: ice in front, fire behind
def flame(pts):
    return pts


def comet_marlin():
    y = 5.0
    b = [
        cube("Body1", (0, y, -1.0), (3.67, 4.67, 5.0)),
        cube("Head", (0, 5.2, -5.2), (4.67, 5.33, 4.33), "Body1", (0, 5.0, -3.2)),
        flat("Snout", "side", 0, [[(-7.0, 3.7), (-7.0, 6.9), (-8.4, 6.6), (-10.0, 6.0), (-10.6, 5.3), (-10.0, 4.6), (-8.0, 3.7)]], (0, 5.2, -6.8), 2.67, "Head"),
        flat("Bill", "side", 0, [[(-9.6, 5.95), (-9.6, 4.75), (-13.0, 5.05), (-16.4, 5.5), (-13.0, 5.75)]], (0, 5.3, -9.8), 0.8, "Snout", glow=(20, 210, 255), light=14),
        flat("Jaw", "side", 0, [[(-3.6, 3.4), (-3.6, 1.9), (-6.4, 1.8), (-9.4, 2.9), (-9.6, 3.4)]], (0, 3.1, -4.0), 3.33, "Head"),
        flat("Crest", "side", 0, [[(-6.6, 7.6), (-5.8, 9.8), (-5.0, 7.8), (-4.0, 10.9), (-3.4, 8.2), (-1.8, 10.2), (-2.6, 7.4)]], (0, 7.7, -4.4), 1.33, "Head"),
        flat("Sail", "side", 0, [[(-2.6, 7.0), (-2.2, 9.6), (-1.0, 12.2), (0.0, 13.6), (0.0, 11.4), (1.4, 12.8), (3.0, 13.2), (2.4, 11.0), (3.8, 11.8), (5.6, 11.6), (4.4, 9.8), (6.0, 9.8), (7.6, 9.0), (5.8, 8.0), (5.6, 6.6)]], (0, 7.2, 0.4), 0.8, "Body1"),
        cube("Body2", (0, y, 3.4), (3.0, 3.67, 4.33), "Body1", (0, y, 1.5)),
        cube("Body3", (0, y, 7.0), (2.0, 2.33, 3.33), "Body2", (0, y, 5.5)),
        flat("Heart", "side", 0, [[(8.0, 6.4), (10.2, 6.2), (11.4, 6.8), (12.8, 5.6), (14.6, 5.0), (12.8, 4.4), (11.4, 3.2), (10.2, 3.8), (8.0, 3.6)]], (0, y, 8.4), 1.0, "Body3", glow=(255, 190, 30), light=16),
        flat("Sparks", "side", 0, [ball(10.6, 8.3, 0.4), ball(12.6, 7.7, 0.3), ball(14.6, 6.9, 0.36), ball(11.6, 2.2, 0.4), ball(13.8, 2.9, 0.3), ball(15.8, 4.2, 0.3), ball(15.4, 8.3, 0.25), ball(16.4, 5.7, 0.36)], (0, y, 8.4), 0.6, "Body3", glow=(255, 220, 60)),
    ]
    # the tail: two burning streamers, three pieces each, blue above and pink below
    U = [[(8.0, 5.0), (8.0, 6.6), (9.0, 8.6), (11.2, 10.6), (12.6, 10.6), (12.4, 9.0), (10.6, 7.2), (9.8, 5.0)],
         [(11.4, 8.6), (11.0, 10.4), (13.0, 12.4), (12.4, 13.4), (14.8, 13.8), (16.0, 13.2), (15.0, 11.4), (12.8, 9.0)],
         [(14.4, 11.8), (14.2, 13.6), (16.6, 14.8), (16.0, 15.6), (19.0, 16.2), (17.8, 14.8), (18.6, 14.4), (16.4, 12.8)]]
    J = [(8.4, 5.6), (11.8, 9.7), (15.0, 12.8)]
    for n, f in (("U", lambda q: q), ("D", lambda q: (q[0], 2 * y - q[1]))):
        par = "Body3"
        for k in range(3):
            jz, jy = f(J[k])
            b.append(flat(f"{n}{k + 1}", "side", 0, [[f(q) for q in U[k]]], (0, jy, jz), (1.0, 0.8, 0.6)[k], par))
            par = f"{n}{k + 1}"
        core = [stroke([(8.8, 5.9), (10.2, 8.2), (12.0, 9.9)], 0.9, 0.7), stroke([(12.0, 9.9), (13.6, 11.6), (15.0, 12.8)], 0.7, 0.4)]
        for k in range(2):
            pts = [[(8.8, 5.9), (10.2, 8.2), (12.0, 9.9)], [(12.0, 10.0), (13.6, 11.8), (15.0, 13.0)]][k]
            b.append(flat(f"{n}Core{k + 1}", "side", 0, [stroke([f(q) for q in pts], (0.9, 0.7)[k], (0.7, 0.4)[k])], (0, *reversed(f(pts[0]))), (1.2, 1.0)[k], f"{n}{k + 1}", glow=(20, 170, 255) if n == "U" else (255, 50, 130)))
    b += two(flat("ShardR", "side", 1.9, [[(-6.4, 7.0), (-5.0, 9.4), (-4.4, 7.4), (-2.6, 9.0), (-3.2, 6.8)]], (1.9, 7.2, -4.6), 1.0, "Head"),
             flat("FireR", "side", 1.85, [[(-3.4, 6.2), (-1.0, 6.9), (0.8, 6.3), (3.0, 6.6), (1.6, 5.6), (4.4, 5.2), (1.8, 4.6), (3.2, 3.6), (0.6, 4.0), (-1.2, 3.3), (-3.4, 3.8)]], (1.85, 5, -3), 0.4, "Body1", glow=(255, 96, 16)),
             flat("PecR", "top", 3.7, [[(1.6, -3.2), (3.6, -2.4), (6.4, 0.2), (8.4, 3.4), (6.6, 2.4), (6.4, 3.8), (4.8, 1.8), (4.2, 2.8), (3.0, 0.6), (1.6, 0.2)]], (1.8, 3.7, -2.0), 0.6, "Body1"))
    return b


FIRE = [(255, 250, 200), (255, 220, 70), (255, 140, 30), (240, 60, 60), (190, 30, 130), (110, 24, 150)]
ION = [(236, 255, 255), (130, 240, 255), (40, 180, 255), (50, 90, 255), (100, 50, 230), (90, 30, 170)]


def paint_marlin(c, box, P):
    b = P["_b"][box]
    rock, dk, ice, ice2, ice3 = P["top"], P["back"], P["ice"], P["ice2"], P["ice3"]

    def comet(x, y, z, i, j):
        """dirty ice: dark rock with frozen seams, the frost thicker towards the nose"""
        n, m = noise(abs(x), y, z, 1.7, 31), noise(abs(x), y, z, 1.3, 7)
        frost = 0.40 + max(0.0, min(0.35, (-z - 3.4) * 0.08)) + (0.12 if y > 7 else 0)
        if n < frost:
            return ice if m > 0.62 else ice2 if m > 0.36 else ice3
        if n < frost + 0.045:
            return (255, 255, 255)
        return rock if m > 0.4 else dk
    if box in ("Head", "Snout", "Jaw"):
        skin(c, b, comet)
        if box == "Head":
            if c.side:  # a stern frozen brow over the eye
                for k in range(8):
                    c.rect(1 + k, 3 + (7 - k) // 3 * 0 + (2 if k < 2 else 1 if k < 5 else 0), 1, 2, dk)
            if c.face in ("front", "bottom"):
                c.rect(0, c.h - 5, c.w, 5, P["mouth"]) if c.face == "front" else c.fill(P["mouth"])
        if box == "Jaw":
            skin(c, b, lambda x, y, z, i, j: P["mouth"] if y > 3.05 else None)
        if box == "Snout":
            skin(c, b, lambda x, y, z, i, j: dk if y < 4.05 else BLACK if math.hypot(z + 8.9, y - 5.8) < 0.28 else None)
    elif box in ("Crest", "ShardL", "ShardR"):
        base = 7.4
        skin(c, b, lambda x, y, z, i, j: ramp([ice3, ice2, ice, (250, 255, 255)], (y - base) / 3.0 + (0.18 if (z * 1.7 + y * 0.6) % 2 < 0.9 else -0.1)))
        rim(c, b, (236, 254, 255))
    elif box in ("Body1", "Body2", "Body3"):
        def f(x, y, z, i, j):  # rock at the front, then embers, then plain fire
            k = (z + 3.5) / 12.0 + 0.30 * (noise(abs(x), y, z * 0.5, 1.2, 13) - 0.5)
            if k < 0.16:
                return comet(x, y, z, i, j)
            crack = noise(abs(x) * 1.4, y * 1.4, z * 0.6, 1.0, 19)
            if k < 0.55:
                return (FIRE[2] if crack > 0.60 else FIRE[3], True) if crack > 0.55 else mix(dk, (120, 30, 60), k)
            return ramp([FIRE[3], FIRE[2], FIRE[1]], (k - 0.55) * 2.4), True
        skin(c, b, f)
    elif box == "Sail":
        def f(x, y, z, i, j):
            k = (y - 6.8) / 6.6 + 0.08 * math.sin(z * 2.2 + y * 0.8) + dith(i, j, 0.05)
            return ramp(ION, k), True
        skin(c, b, f)
    elif box.startswith("Pec"):
        skin(c, b, lambda x, y, z, i, j: (ramp(ION, (abs(x) - 1.6) / 6.6 + dith(i, j, 0.05)), True))
    else:  # streamers
        stops = ION if box[0] == "U" else FIRE

        def f(x, y, z, i, j):
            d = abs(y - 5.0)
            along = math.hypot(z - 8.0, d) / 15.0
            return ramp(stops, 0.16 + along * 0.95 + 0.06 * math.sin(d * 2.4 - z * 1.6) + dith(i, j, 0.05)), True
        skin(c, b, f)


P_MARLIN = pal((74, 66, 112), (44, 36, 78), (150, 220, 250), (190, 240, 255), ice=(214, 248, 255), ice2=(120, 214, 250), ice3=(66, 150, 224), mouth=(30, 16, 50), lid=(58, 48, 92))


def ma_tail(t, amp, f=1, lag=0.75):
    p = swish(f * t, ["Body2", "Body3"], amp * 0.6, lag=lag, grow=1.0)
    for n, ph in (("U", 0.0), ("D", 0.7)):
        for k in range(3):
            p[f"{n}{k + 1}"] = (0.10 * s(2 * f * t, ph - 1.1 * k), amp * (0.45, 0.65, 0.95)[k] * s(f * t, -lag * (k + 3) - ph * 0.6), 0)
    p["Heart"] = (0.14 * s(3 * f * t), amp * 0.5 * s(f * t, -lag * 3), 0)
    p["Sparks"] = (0.3 * s(f * t, 1.0), amp * 0.9 * s(f * t, -lag * 4), 0)
    return p


def ma_fire(t, f=1, a=1.0):
    return {"Sail": (0.05 * a * s(3 * f * t), 0, 0.10 * a * s(f * t, -0.8)), "FireL": (0.05 * a * s(4 * f * t), 0, 0), "FireR": (-0.05 * a * s(4 * f * t, 0.8), 0, 0)}


def ma_pecs(up, sweep=0.0, amp=0.0, f=1, t=0.0):
    return both({"PecR": (0.4 * amp * s(f * t, 1), -sweep, up + amp * s(f * t))})


def ma_swim(t):
    pose = add(ma_tail(t, 0.55), ma_fire(t), ma_pecs(-0.20, 0.1, 0.22, 1, t), {"Head": (0.02 * s(t), 0.12 * s(t, 0.5), 0), "Jaw": (-0.12 - 0.05 * s(t), 0, 0)})
    return pose, (0.1 * s(t, 2), 0.35 * s(t, 0.3), 0, 0.04 * s(t, 1.6), 0.12 * s(t, 3.6), 0.06 * s(t, 0.8))


def ma_chase(t):  # a streak across the sky, slashing its bill from side to side
    pose = add(ma_tail(t, 0.75, 2), ma_fire(t, 2, 2.0), ma_pecs(-0.05, 0.75, 0.10, 2, t), {"Head": (0.03, 0.26 * s(2 * t, 0.4), 0.05 * s(2 * t)), "Jaw": (-0.30 - 0.14 * s(2 * t), 0, 0), "Sail": (0, 0, 0)})
    return pose, (0.15 * s(2 * t, 2), 1.0 + 0.4 * s(t), 0.3 * s(t, 1), -0.04 + 0.05 * s(t, 1.6), 0.14 * s(2 * t, 3.4), 0.30 * s(t))


def ma_idle(t):
    k = bump(t, 0.46, 0.74)  # a proud toss of the bill
    pose = add(ma_tail(t, 0.36), ma_fire(t, 2), ma_pecs(-0.10 + 0.4 * k, 0, 0.18, 2, t), {"Head": (0.34 * k, 0.16 * s(t), 0), "Jaw": (-0.10 - 0.30 * k, 0, 0)})
    return pose, (0, 0.35 * s(t), 0, 0.12 * k + 0.02 * s(t), 0.05 * s(t, 1), 0.03 * s(t))


def ma_sleep(t):  # burnt low, bill stuck in the sand
    b = s(t)
    pose = add(ma_pecs(-0.45, 0.35), {"Head": (-0.10 + 0.015 * b, 0, 0), "Jaw": (0, 0, 0), "Body2": (0.03, 0.14, 0), "Body3": (0.05, 0.20, 0), "Sail": (0, 0, 0.55 + 0.04 * b), "Heart": (0, 0.2, 0),
                                                    "U1": (0.35, 0.25, 0), "U2": (0.30, 0.25 + 0.04 * b, 0), "U3": (0.25, 0.3 + 0.06 * s(t, -1), 0), "D1": (-0.66, 0.10, 0), "D2": (-0.12, 0.12, 0), "D3": (-0.10, 0.15 + 0.05 * b, 0), "Sparks": (0, 0.2, 0)})
    return pose, (0, -1.60 + 0.10 * b, 0, -0.03, 0, 0.12 + 0.01 * b)


def ma_attack(t):  # winds up like a fencer, then one long lunge and a slash
    rest = ma_swim(0)
    wind = (add(ma_pecs(0.55, -0.3), {"Head": (0.10, 0.45, 0), "Jaw": (-0.05, 0, 0), "Body2": (0, 0.4, 0), "Body3": (0, 0.45, 0), "U1": (0, 0.4, 0), "U2": (0, 0.4, 0), "D1": (0, 0.4, 0), "D2": (0, 0.4, 0)}), (0, 1.0, 3.6, 0.16, 0.42, 0.18))
    stab = (add(ma_pecs(0.0, 0.95), {"Head": (0, 0, 0), "Jaw": (-0.35, 0, 0)}), (0, 1.0, -6.0, -0.05, 0, 0))
    cut = (add(ma_pecs(0.15, 0.5), {"Head": (0, -0.50, 0), "Jaw": (-0.5, 0, 0), "Body2": (0, -0.3, 0), "Body3": (0, -0.35, 0)}), (0, 0.8, -5.2, -0.02, -0.40, -0.25))
    pose, root = keys(t, (0, rest), (0.24, wind, ease_out), (0.32, wind), (0.46, stab, ease_in), (0.50, stab), (0.60, cut, ease_out), (0.68, cut), (1, rest))
    k = ring(t, 0.46, 4, 3)
    return add(pose, ma_fire(t, 3, 2 * gate(t, 0.1, 0.9, 0.1)), {"U1": (0.25 * k, 0, 0), "U2": (0.35 * ring(t, 0.49, 4, 3), 0, 0), "U3": (0.5 * ring(t, 0.52, 4, 3), 0, 0), "D1": (-0.25 * k, 0, 0), "D2": (-0.35 * ring(t, 0.49, 4, 3), 0, 0), "D3": (-0.5 * ring(t, 0.52, 4, 3), 0, 0)}), root


def ma_wake(t):  # flares up from the tail forward
    a, z = ma_sleep(0), ma_idle(0)
    mid = (add(a[0], {"Sail": (0, 0, -0.7), "U1": (-0.6, 0, 0), "U2": (-0.6, 0, 0), "U3": (-0.5, 0, 0), "D1": (0.45, 0, 0), "D2": (0.40, 0, 0), "D3": (0.3, 0, 0)}), (0, -1.5, 0, -0.03, 0, 0.10))
    up = (add(ma_pecs(0.6), {"Head": (0.32, 0, 0), "Jaw": (-0.55, 0, 0)}), (0, 2.6, 0.6, 0.30, 0, 0))
    pose, root = keys(t, (0, a), (0.08, a), (0.22, mid, back_out), (0.32, mid), (0.48, up, ease_out), (0.56, up), (0.74, z), (1, z))
    k = ring(t, 0.20, 5, 2.5)
    return add(pose, ma_fire(t, 3, 2 * gate(t, 0.15, 0.9, 0.08)), {"U2": (0.3 * k, 0.3 * k, 0), "U3": (0.4 * k, 0.4 * k, 0), "D2": (-0.3 * k, 0.3 * k, 0), "D3": (-0.4 * k, 0.4 * k, 0), "Head": (0, 0.30 * ring(t, 0.46, 4, 3), 0)}), root


guardian("Comet Marlin", comet_marlin(), P_MARLIN, paint_marlin, clipset(
    "CometMarlinClips", (1.5, ma_swim), (0.76667, ma_chase), (4.0, ma_idle), (4.4, ma_sleep), (1.1, ma_attack), (1.4, ma_wake), 0.51), 28,
    [Eye("Head", 2, 5, 6, 4, "side", white=(255, 226, 60), pupil=(40, 10, 60), pupil_at=(0, 1), ring=(30, 20, 60))], EDGE)


# ================================================================ CONSTELLATION SHARK: only the stars know it is there
def wires(*paths):
    """one-pixel lines through points: a star map"""
    px = set()
    for pts in paths:
        for (a0, b0), (a1, b1) in zip(pts, pts[1:]):
            i0, j0, i1, j1 = a0 * PX, b0 * PX, a1 * PX, b1 * PX
            n = max(1, math.ceil(max(abs(i1 - i0), abs(j1 - j0))))
            for k in range(n + 1):
                px.add((math.floor(i0 + (i1 - i0) * k / n), math.floor(j0 + (j1 - j0) * k / n)))
    f = lambda u, v: (math.floor(u * PX), math.floor(v * PX)) in px
    f.box = (min(p[0] for p in px) / PX, (max(p[0] for p in px) + 1) / PX, min(p[1] for p in px) / PX, (max(p[1] for p in px) + 1) / PX)
    return f


def star(u, v, r=0.5, long=0.0):
    """a dot, or with `long` a four-pointed twinkle"""
    i, j = math.floor(u * PX), math.floor(v * PX)
    q = round(r * PX)
    l = round(long * PX)

    def f(a, b_):
        di, dj = abs(math.floor(a * PX) - i), abs(math.floor(b_ * PX) - j)
        return di + dj <= q or (di == 0 and dj <= l) or (dj == 0 and di <= l)
    m = max(r, long) + 0.5
    f.box = (u - m, u + m, v - m, v + m)
    return f


def dot(u, v):
    """a small square star"""
    i, j = round(u * PX), round(v * PX)
    return rect((i - 1) / PX, (i + 1) / PX, (j - 1) / PX, (j + 1) / PX)


NIGHT = (40, 30, 120, 0.42)
LINES, STARS = (30, 160, 255), (255, 214, 60)


def constellation_shark():
    y = 5.4
    b = [
        flat("Body1", "side", 0, [[(-5.0, 8.0), (-1.0, 8.6), (2.4, 8.2), (2.4, 2.9), (-1.6, 2.2), (-5.0, 2.7)]], (0, y, -1.0), 5.0, glass=NIGHT),
        flat("Head", "side", 0, [[(-4.6, 7.9), (-4.6, 4.4), (-11.6, 4.8), (-12.6, 5.6), (-11.4, 6.3), (-8.0, 7.4)]], (0, 5.4, -4.6), 4.4, "Body1", glass=NIGHT),
        flat("Jaw", "side", 0, [[(-4.4, 4.4), (-4.4, 2.8), (-7.0, 2.9), (-10.6, 3.9), (-10.9, 4.4)]], (0, 4.1, -4.8), 3.8, "Head", glass=NIGHT),
        flat("Body2", "side", 0, [[(2.0, 8.0), (7.0, 6.9), (7.0, 4.2), (2.0, 3.1)]], (0, y, 2.2), 3.8, "Body1", glass=NIGHT),
        flat("Body3", "side", 0, [[(6.6, 6.8), (11.0, 6.0), (11.0, 5.0), (6.6, 4.3)]], (0, y, 6.8), 2.2, "Body2", glass=NIGHT),
        flat("Tail", "side", 0, [[(10.4, 6.2), (12.0, 7.6), (14.8, 11.6), (15.8, 11.4), (14.4, 7.6), (13.4, 5.6), (14.4, 3.0), (14.6, 1.2), (13.0, 2.2), (10.4, 4.8)]], (0, 5.5, 10.8), 0.8, "Body3", glass=NIGHT),
        flat("Dorsal", "side", 0, [[(-2.2, 8.2), (0.8, 12.4), (2.0, 12.8), (1.4, 10.2), (2.0, 8.0)]], (0, 8.3, -0.4), 0.8, "Body1", glass=NIGHT),
        cube("Eyes", (0, 6.0, -9.2), (4.67, 1.67, 2.67), "Head"),
        flat("TailMap", "side", 0, [wires([(10.8, 5.5), (15.2, 11.4), (13.4, 5.6), (14.3, 1.6), (10.8, 5.5)])], (0, 5.5, 10.8), 1.13, "Tail", glow=LINES),
        flat("TailStars", "side", 0, [star(15.2, 11.4, 0.67, 1.33), star(13.4, 5.6, 0.34), star(14.3, 1.6, 0.67, 1.0)], (0, 5.5, 10.8), 1.33, "Tail", glow=STARS),
        flat("DorsalMap", "side", 0, [wires([(-1.9, 8.4), (1.4, 12.4), (1.6, 8.4)])], (0, 8.3, -0.4), 1.13, "Dorsal", glow=LINES),
        flat("DorsalStar", "side", 0, [star(1.4, 12.4, 0.67, 1.67)], (0, 8.3, -0.4), 1.33, "Dorsal", glow=(255, 60, 200), light=10),
        flat("Map3", "side", 0, [wires([(6.7, 6.6), (10.8, 5.5), (6.7, 4.5)])], (0, y, 6.8), 2.4, "Body3", glow=LINES),
        flat("Lunch", "side", 0, [wires([(-2.6, 5.6), (-1.2, 6.8), (1.0, 5.4), (2.0, 6.4), (2.0, 4.4), (1.0, 5.4), (-1.2, 4.3), (-2.6, 5.6)])], (0, 5.4, -0.4), 0.5, "Body1", glow=(255, 120, 30)),
        flat("Orbit", "front", 0.2, [ball(0, y, 7.2, 6.2)] + [stroke([(6.3 * math.cos(TAU * k / 8), y + 6.3 * math.sin(TAU * k / 8)), (7.4 * math.cos(TAU * k / 8), y + 7.4 * math.sin(TAU * k / 8))], 0.7) for k in range(8)], (0, y, 0.2), 0.33, "Body1", step=2, glow=(130, 50, 255)),
        flat("TeethTop", "front", -11.35, [[(x - 0.42, 4.9), (x + 0.42, 4.9), (x, 3.5)] for x in (-1.6, -0.55, 0.55, 1.6)], (0, 4.7, -11.2), 0.4, "Head", glow=(170, 235, 255)),
    ]
    h = [wires([(-12.3, 5.6), (-8.4, 7.1), (-4.8, 7.7), (-4.8, 4.7), (-11.6, 4.9), (-12.3, 5.6)], [(-4.8, 7.7), (-7.0, 4.8), (-8.4, 7.1)])]
    b1 = [wires([(-4.7, 7.7), (-1.0, 8.3), (2.2, 7.9), (2.2, 3.2), (-1.6, 2.5), (-4.7, 3.0), (-4.7, 7.7)], [(-4.7, 3.0), (-1.0, 8.3)])]
    b2 = [wires([(2.3, 7.8), (6.8, 6.7), (6.8, 4.5), (2.3, 3.3), (6.8, 6.7)])]
    b.append(flat("TeethLow", "front", -10.6, [[(x - 0.42, 4.0), (x + 0.42, 4.0), (x, 5.3)] for x in (-1.1, 0.0, 1.1)], (0, 4.1, -10.6), 0.4, "Jaw", glow=(170, 235, 255)))
    b += two(flat("MapJR", "side", 1.97, [wires([(-4.6, 4.2), (-10.6, 4.2), (-7.0, 3.1), (-4.6, 3.0), (-4.6, 4.2)])], (1.97, 4.1, -4.8), 0.3, "Jaw", glow=LINES),
             flat("MapHR", "side", 2.27, h, (2.27, 5.4, -4.6), 0.3, "Head", glow=LINES),
             flat("MapAR", "side", 2.57, b1, (2.57, y, -1), 0.3, "Body1", glow=LINES),
             flat("MapBR", "side", 1.97, b2, (1.97, y, 2.2), 0.3, "Body2", glow=LINES),
             flat("StarAR", "side", 2.67, [dot(-4.7, 7.7), star(-1.0, 8.3, 0.67), dot(2.2, 7.9), dot(2.2, 3.2), star(-1.6, 2.5, 0.67), dot(-4.7, 3.0)], (2.67, y, -1), 0.4, "Body1", glow=STARS),
             flat("TeethR", "side", 2.0, [[(z - 0.4, 4.7), (z + 0.4, 4.7), (z, h_)] for z, h_ in ((-10.4, 3.5), (-9.2, 3.9), (-8.0, 3.5), (-6.8, 3.9))], (2.0, 4.7, -8.6), 0.4, "Head", glow=(170, 235, 255)),
             flat("PecR", "top", 3.6, [[(2.2, -3.4), (4.6, -2.2), (8.4, 1.8), (9.0, 3.0), (6.8, 2.2), (2.2, 0.4)]], (2.4, 3.6, -1.8), 0.7, "Body1", glass=NIGHT),
             flat("PecMapR", "top", 3.6, [wires([(2.4, -3.0), (8.4, 2.6), (2.4, 0.2)])], (2.4, 3.6, -1.8), 1.0, "PecR", glow=LINES))
    return b


def paint_constellation(c, box, P):
    if box == "Eyes":
        c.fill(P["top"])
        c.row(0, P["back"])
        if c.face == "top":
            c.fill(P["back"])


P_CONST = pal((24, 16, 66), (14, 8, 40), (40, 30, 110), (70, 60, 170), lid=(40, 30, 110))


def co_body(t, amp, f=1, lag=0.85):
    return swish(f * t, ["Body2", "Body3", "Tail"], amp, lag=lag, grow=1.1)


def co_orbit(t, steps):
    return {"Orbit": (0.12 * s(t), 0.12 * s(t, 1.5), turn(t, steps, TAU / 8))}


def co_pecs(up, sweep=0.0, amp=0.0, f=1, t=0.0):
    return both({"PecR": (0.4 * amp * s(f * t, 1), -sweep, up + amp * s(f * t))})


def co_swim(t):
    pose = add(co_body(t, 0.50), co_orbit(t, 1), co_pecs(-0.14, 0, 0.10, 1, t), {"Head": (0, 0.13 * s(t, 0.6), 0), "Jaw": (-0.20 - 0.05 * s(t), 0, 0), "Lunch": (0.12 * s(t), 0, 0.3 * s(t, 1))})
    return pose, (0.15 * s(t, 2), 0.35 * s(t, 0.3), 0, 0.03 * s(t, 1.6), 0.11 * s(t, 3.6), 0.06 * s(t, 0.8))


def co_chase(t):
    pose = add(co_body(t, 0.85, 2, 1.0), co_orbit(t, 3), co_pecs(-0.05, 0.35, 0.12, 2, t), {"Head": (0.14, 0.16 * s(2 * t, 0.7), 0), "Jaw": (-0.62 - 0.14 * s(2 * t), 0, 0), "Lunch": (0.3 * s(2 * t), 0, 0.3 * s(2 * t, 1))})
    return pose, (0.2 * s(2 * t, 2), 0.9 + 0.3 * s(2 * t), 0, 0.05 * s(2 * t, 1), 0.16 * s(2 * t, 3.6), 0.14 * s(t))


def co_idle(t):  # circles its prey with its eyes; its lunch still swims about inside it
    k = bump(t, 0.5, 0.8)
    pose = add(co_body(t, 0.30), co_orbit(t, 2), co_pecs(-0.10, 0, 0.14, 1, t), {"Head": (0.06 * k, 0.34 * s(t, 0.3), 0.06 * s(t)), "Jaw": (-0.14 - 0.42 * k, 0, 0), "Lunch": (0.25 * s(3 * t), 0, 0.5 * s(2 * t))})
    return pose, (0, 0.40 * s(t), 0, 0.03 * s(t, 1), 0.10 * s(t, 0.6), 0.05 * s(t))


def co_sleep(t):
    b = s(t)
    pose = add(co_pecs(-0.35, 0.15), {"Head": (-0.05 + 0.02 * b, 0.10, 0), "Jaw": (-0.03 - 0.03 * b, 0, 0), "Body2": (0, 0.18, 0), "Body3": (0, 0.28, 0), "Tail": (0, 0.30 + 0.04 * b, 0), "Orbit": (0.05 * b, 0, turn(0, 1, TAU / 8) + 0.05 * b), "Lunch": (0.08 * b, 0, 0.1 * b)})
    return pose, (0, -2.0 + 0.14 * b, 0, 0.01 * b, 0, 0.14 + 0.02 * b)


def co_attack(t):
    rest = co_swim(0)
    rear = (add(co_pecs(0.5, -0.2), {"Head": (-0.12, 0.2, 0), "Jaw": (0, 0, 0), "Body2": (0, 0.4, 0), "Body3": (0, 0.45, 0), "Tail": (0, 0.45, 0)}), (0, 0.4, 3.2, -0.10, 0.25, 0.15))
    gape = (add(co_pecs(0.2, 0.6), {"Head": (0.62, 0, 0), "Jaw": (-1.15, 0, 0), "Body2": (0, -0.2, 0), "Body3": (0, -0.3, 0)}), (0, 2.2, -3.6, 0.10, -0.05, 0))
    bite = (add(co_pecs(-0.2, 0.3), {"Head": (-0.16, 0, 0), "Jaw": (0.02, 0, 0), "Body2": (0, 0.2, 0), "Body3": (0, 0.3, 0), "Tail": (0, 0.4, 0)}), (0, 0.6, -5.8, -0.12, 0, 0))
    pose, root = keys(t, (0, rest), (0.24, rear, ease_out), (0.31, rear), (0.45, gape, ease_out), (0.51, bite, ease_in), (0.62, bite), (1, rest))
    k = ring(t, 0.51, 4.5, 3.4)  # shakes its head with the prize
    return add(pose, co_orbit(t, 3), {"Head": (0, 0.55 * k, 0.15 * k), "Body2": (0, -0.35 * k, 0), "Body3": (0, -0.3 * k, 0), "Tail": (0, 0.5 * ring(t, 0.54, 4.5, 3), 0), "Lunch": (0.6 * k, 0, 0.8 * k)}), (*root[:4], root[4] - 0.16 * k, root[5])


def co_wake(t):
    a, z = co_sleep(0), co_idle(0)
    up = (add(co_pecs(0.5), {"Head": (0.30, 0, 0), "Jaw": (-0.8, 0, 0)}), (0, 2.6, 0, 0.18, 0, 0))
    pose, root = keys(t, (0, a), (0.14, a), (0.24, (add(a[0], {"Head": (0.12, -0.25, 0)}), (0, -1.6, 0, 0.03, 0, 0.0)), back_out), (0.32, (add(a[0], {"Head": (0.12, -0.25, 0)}), (0, -1.6, 0, 0.03, 0, 0.0))), (0.48, up, ease_out), (0.56, up), (0.74, z), (1, z))
    k = ring(t, 0.44, 4, 3)
    pose = add(pose, {"Head": (0, 0.35 * k, 0), "Body2": (0, -0.35 * k, 0), "Body3": (0, -0.4 * k, 0), "Tail": (0, 0.5 * k, 0)})
    pose["Orbit"] = (0.4 * k, 0.4 * ring(t, 0.44, 3, 3), turn(0, 1, TAU / 8) + TAU / 8 * 2 * 0)
    return pose, root


guardian("Constellation Shark", constellation_shark(), P_CONST, paint_constellation, clipset(
    "ConstellationSharkClips", (fr(55), co_swim), (0.8, co_chase), (fr(121), co_idle), (4.4, co_sleep), (1.0, co_attack), (1.4, co_wake), 0.51), 26,
    [Eye("Eyes", 1, 1, 6, 4, "side", white=(255, 230, 90), pupil=(16, 6, 40), pupil_at=(0, 1)), Eye("Eyes", 0, 1, 4, 4, "front", white=(255, 230, 90), pupil=(16, 6, 40), pupil_at=(2, 1))], EDGE)


# ================================================================ GALAXY JELLYFISH: a jellyfish with a galaxy turning on its bell
def ribbon(f0, y0, y1, w0, w1, amp=0.55, k=1.15, ph=0.0):
    """a wavy band of light hanging from y0 down to y1, round the line u = f0"""
    f = lambda u, v: y1 <= v <= y0 and abs(u - f0 - amp * math.sin(v * k + ph)) <= (w1 + (w0 - w1) * max(0.0, v / 11.0)) / 2
    m = amp + max(w0, w1)
    f.box = (f0 - m, f0 + m, y1, y0)
    return f


def arm(r0, r1, lead, w0, w1):
    """a slice (from r0 out to r1) of a galaxy with two arms that trail behind its spin; lead = how far the band sits
    behind the front of its arm, w0 / w1 = how wide it is in the middle / at the tip (1 = half a turn)"""
    def f(u, v):
        d = math.hypot(u, v)
        if d > r1 or max(abs(u), abs(v)) < r0:  # (the square hole is out of sight under the next step)
            return False
        d = min(d, r1 - 0.65)  # straight ends where an arm runs over the edge of its step
        a = (math.atan2(v, u) / PI - 1.55 * (d / 7.0) ** 0.75 - lead) % 1.0
        return a < w0 + (w1 - w0) * d / 7.0
    f.box = (-r1, r1, -r1, r1)
    return f


GJ_RIB = {"F": ("front", -2.5, 0.0, 3), "B": ("front", 2.5, 2.0, 3), "R": ("side", 3.1, 1.0, 2), "L": ("side", -3.1, 3.1, 2)}  # plane, where, wave, pieces
GJ_COL = {"F": ((40, 220, 255), (40, 130, 255), (120, 70, 255)), "R": ((255, 60, 200), (190, 50, 255))}
GJ_COL["B"], GJ_COL["L"] = GJ_COL["F"], GJ_COL["R"]


GJ_UP = 1.67  # the drawing below has the bell's edge at y = 11; everything is lifted this much so the ribbons clear the floor


def galaxy_jellyfish():
    # the bell: three crossed blocks make a stepped octagon, lower at the slanted corners, and round steps close the dome
    edge = lambda a, r: (lambda q: (q * math.cos(a), q * math.sin(a)))(r / (abs(math.cos(a)) ** 2.6 + abs(math.sin(a)) ** 2.6) ** (1 / 2.6))
    b = [
        cube("Bell", (0, 13.17, 0), (8.67, 4.33, 15.0), None, (0, 13.0, 0)),
        cube("BellX", (0, 13.17, 0), (15.0, 4.33, 8.67), "Bell"),
        cube("BellD", (0, 13.17, 0), (11.67, 4.33, 11.67), "Bell"),
        flat("Dome1", "top", 16.35, [blob(0, 0, 13.2, 13.2, 2.3)], (0, 15.6, 0), 2.2, "Bell"),
        flat("Dome2", "top", 18.25, [ball(0, 0, 4.9)], (0, 17.6, 0), 1.9, "Dome1"),
        # the galaxy: every step carries its own slice of the arms, thick enough to run down over the edge of the step.
        # Arm1 is the bone that turns, the rest rides on it
        flat("Arm1", "top", 16.57, [arm(3.4, 7.3, 0.0, 0.34, 0.20)], (0, 16.3, 0), 2.3, "Dome1", glow=(40, 215, 255), light=16),
        flat("Arm2", "top", 18.5, [arm(1.2, 5.4, 0.0, 0.34, 0.20)], (0, 18.2, 0), 2.03, "Arm1", glow=(40, 215, 255)),
        flat("Trail1", "top", 16.52, [arm(3.1, 7.3, 0.30, 0.20, 0.10)], (0, 16.3, 0), 2.2, "Arm1", glow=(255, 50, 200)),
        flat("Trail2", "top", 18.45, [arm(1.2, 5.4, 0.30, 0.20, 0.10)], (0, 18.2, 0), 1.93, "Arm1", glow=(255, 50, 200)),
        flat("Core", "top", 19.65, [ball(0, 0, 1.75), [(q * math.cos(TAU * k / 8), q * math.sin(TAU * k / 8)) for k in range(8) for q in ((0.9,) if k % 2 else (3.4,))]],
             (0, 19.2, 0), 1.0, "Arm1", glow=(255, 200, 60), light=10),
        flat("Rim", "top", 10.75, [blob(0, 0, 15.8, 15.8, 2.6)] + [ball(*edge(TAU * (k + 0.5) / 12, 8.0), 1.45) for k in range(12)],
             (0, 10.9, 0), 0.67, "Bell", glow=(255, 60, 200), light=14),
        flat("Under", "top", 10.05, [ball(0, 0, 5.6)], (0, 10.6, 0), 1.33, "Bell", step=2),
    ]
    for q, pl, k in (("F", "front", -7.0), ("B", "front", 7.0), ("R", "side", 7.0), ("L", "side", -7.0)):
        j = (0, 10.5, k) if pl == "front" else (k, 10.5, 0)
        b.append(flat("Hem" + q, pl, k, [rect(-4.67, 4.67, 10.0, 10.67)] + [ball(3.11 * n, 10.0, 1.56) for n in (-1, 0, 1)], j, 0.67, "Bell"))
    for q, (pl, k, ph, n) in GJ_RIB.items():
        cuts = ((9.8, 5.7), (6.1, 2.0), (2.4, -1.67)) if n == 3 else ((9.8, 4.8), (5.2, -0.4))
        for m, (y0, y1) in enumerate(cuts):
            u = 0.85 * math.sin((y0 - 0.2) * 0.9 + ph)
            j = (u, y0 - 0.2, k) if pl == "front" else (k, y0 - 0.2, u)
            b.append(flat(f"Rib{q}{m + 1}", pl, k, [ribbon(0, y0, y1, 4.6, 2.0, 0.85, 0.9, ph)], j, 0.5, f"Rib{q}{m}" if m else "Under", glow=GJ_COL[q][m]))
    for q, z in (("F", -5.4), ("B", 5.4)):
        b += two(cube(f"Str{q}1R", (5.4, 8.35, z), (0.8, 4.7, 0.8), "Bell", (5.4, 10.5, z)),
                 flat(f"Str{q}2R", "front", z, [stroke([(5.4, 6.5), (5.85, 5.4), (5.0, 3.9), (5.4, 2.4)], 0.67), star(5.4, 1.9, 0.8, 1.5)], (5.4, 6.2, z), 0.5, f"Str{q}1R", glow=(255, 205, 50)))
    for q in b:
        q.at, q.joint = (q.at[0], q.at[1] + GJ_UP, q.at[2]), (q.joint[0], q.joint[1] + GJ_UP, q.joint[2])
    return b


GJ_EYE = [  # a whole little sky in each eye
    "wwwwww",
    "wkkkkw",
    "kwwkkk",
    "kwwkkp",
    "kkkkpc",
    "kkkpcw",
    "wkpcww",
]


def paint_galaxy(c, box, P):
    b = P["_b"][box]

    def sky(x, y, z, i, j):  # night at the top, glowing dusk down at the rim, with stars and star dust
        k = (15.3 + GJ_UP - y) / 4.3
        n = noise(x, y, z, 2.6, 8)
        q = ramp([P["n4"], P["n4"], P["n3"], P["n2"], P["n1"]], k * 0.86 + (n - 0.5) * 0.45 + dith(i, j, 0.07))
        r = rnd3(i, j, zlib.crc32((box + c.face).encode()) % 997)
        if r < 0.012:
            return P["trim"], True
        if r < 0.034:
            return (255, 255, 255), True
        if r < 0.05:
            return (120, 225, 255), True
        return q

    if box.startswith("Bell"):
        skin(c, b, sky)
        if c.face in ("top", "bottom"):
            if c.face == "top":
                c.border(P["edge2"])
            return
        c.row(0, P["edge2"])
        c.row(c.h - 1, P["edge"])
        big = [(4, 5), (c.w - 6, 4), (c.w // 2, 8)] if box != "Bell" or c.face != "front" else []
        for i, j in big if c.w > 30 or c.face == "back" else []:  # a few big twinkling stars
            for p, q in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                c.put(i + p, j + q, (255, 255, 255) if p == q == 0 else P["trim"], True)
        if box == "Bell" and c.face == "front":
            m = c.w // 2
            for j in range(2, c.h - 1):  # a calm, lighter face so the eyes stand out
                for i in range(2, c.w - 2):
                    if (i in (2, c.w - 3) and j in (2, c.h - 2)):
                        continue
                    c.put(i, j, mix(P["face"], P["face2"], round(4 * (j - 2) / (c.h - 4)) / 4))
            c.put(m - 3, 9, P["ink"], True), c.put(m + 2, 9, P["ink"], True)
            c.rect(m - 3, 10, 6, 1, P["ink"], True)
            c.rect(m - 2, 11, 4, 1, P["ink"], True)
            c.rect(m - 1, 11, 2, 1, P["tongue"], True)
            c.rect(m - 1, 1, 2, 4, P["trim"], True), c.rect(m - 2, 2, 4, 2, P["trim"], True)  # a star on its forehead
            c.rect(2, 11, 3, 1, P["blush"], True), c.rect(c.w - 5, 11, 3, 1, P["blush"], True)

            def pupils():
                col = {"w": (255, 255, 255), "k": P["ink"], "p": (255, 90, 220), "c": (70, 225, 255)}
                for x0 in (3, c.w - 9):
                    for j, row in enumerate(GJ_EYE):
                        for i, ch in enumerate(row):
                            c.put(x0 + i, 3 + j, col[ch], True)
            after_eyes(c, pupils)
    elif box.startswith("Dome"):
        def glowing(x, y, z, i, j):  # the haze round the bright middle
            d = math.hypot(x, z) / 6.4
            q = ramp([P["n1"], P["n2"], P["n3"], P["n4"], P["n4"]], d + (noise(x, y, z, 1.8, 3) - 0.5) * 0.35 + dith(i, j, 0.08))
            r = rnd3(i, j, 77)
            return ((255, 255, 255), True) if r < 0.03 else (P["trim"], True) if r < 0.045 else q
        skin(c, b, glowing)
        rim(c, b, P["n3"])
    elif box == "Under":
        def mouth(x, y, z, i, j):  # rings of light round a dark middle
            d = math.hypot(x, z)
            a = (math.atan2(z, x) / TAU * 12) % 1.0
            if d < 1.6:
                return P["ink"]
            if d < 2.1:
                return P["edge"], True
            return mix(P["n1"], P["n3"], min(1, (d - 2) / 3.4)) if a > 0.25 else (P["edge"], True)
        skin(c, b, mouth)
    elif box.startswith("Hem"):
        def hem(x, y, z, i, j):
            u = z if abs(x) > 6 else x
            cell = (u + 4.67) % 3.11 - 1.56
            if abs(cell) + abs(y - GJ_UP - 9.9) < 0.62:
                return P["trim"], True
            return ramp([P["n1"], P["n2"], P["n3"]], (10.6 + GJ_UP - y) / 2.2 + dith(i, j, 0.12))
        skin(c, b, hem)
        rim(c, b, P["edge"], True)
    elif box.startswith("Str"):
        for j in range(c.h):  # violet at the bell, turning to starlight
            c.row(j, ramp([P["n2"], P["n1"], P["edge"], P["trim"]], round((j + 0.5) / c.h * 8) / 8) if c.face not in ("top", "bottom") else P["n1"])


P_GALAXY = pal((92, 56, 214), (60, 36, 170), (190, 70, 230), (150, 110, 255), ink=(26, 10, 70), tongue=(255, 90, 150), blush=(255, 110, 200), face=(116, 74, 236), face2=(160, 84, 244),
               n1=(206, 60, 226), n2=(132, 56, 228), n3=(84, 48, 206), n4=(54, 38, 166), trim=(255, 214, 80), edge=(255, 120, 230), edge2=(112, 84, 240), lid=(98, 60, 214))


GJ_BED = -9.1  # how far it sinks to lie down


def gj_ribs(t, amp=0.22, f=1, trail=0.0, spread=0.10, curl=0.0):
    """trail = everything streams backwards; spread = the four bands apart"""
    out = {}
    for n, (q, (ax, sg)) in enumerate({"F": (0, 1), "B": (0, -1), "R": (2, 1), "L": (2, -1)}.items()):
        for k in range(GJ_RIB[q][3]):
            a = amp * (0.6, 1.0, 1.35)[k] * s(f * t, 0.8 * n - 1.1 * k)
            v = [-trail * (0.5, 0.35, 0.3)[k], 0.0, 0.0]
            v[ax] += sg * (spread * (1.0, 0.3, 0.2)[k] + curl * (0.2, 0.6, 1.0)[k]) + a
            out[f"Rib{q}{k + 1}"] = tuple(v)
    for q, sg in (("F", 1), ("B", -1)):
        for k, m in ((1, 0.7), (2, 1.2)):
            for r, sx in (("R", 1), ("L", -1)):
                w = amp * m * s(f * t, 0.6 * sx + 1.5 * sg - 0.9 * k)
                out[f"Str{q}{k}{r}"] = (sg * (spread + 0.5 * curl) * 0.6 - trail * 0.55 + w, 0, sx * ((spread + 0.5 * curl) * 0.6 + 0.6 * w))
    return out


def gj_hem(a):
    """the skirt under the rim: a > 0 flares out, a < 0 draws in"""
    return {"HemF": (a, 0, 0), "HemB": (-a, 0, 0), "HemR": (0, 0, a), "HemL": (0, 0, -a)}


def gj_sky(t, steps):
    """the galaxy turns (it looks the same after half a turn)"""
    return {"Arm1": (0, turn(t, steps, TAU / 2), 0)}


def gj_pulse(t):
    """squeeze (quick) and glide (slow): 1 = drawn in"""
    t %= 1.0
    return smooth(t / 0.28) if t < 0.28 else 1 - smooth((t - 0.28) / 0.72)


def gj_swim(t):
    p = gj_pulse(t)
    pose = add(gj_ribs(t, 0.20, 1, 0.35, 0.24 - 0.20 * p), gj_hem(0.40 - 0.75 * p), gj_sky(t, 2))
    return pose, (0.2 * s(t, 1), 0.6 + 0.9 * s(t, -1.9), 0, -0.10 + 0.05 * s(t, -1), 0.06 * s(t), 0.05 * s(t, 1.4))


def gj_chase(t):
    p = gj_pulse(2 * t)
    pose = add(gj_ribs(t, 0.26, 2, 1.0, 0.26 - 0.20 * p), gj_hem(0.55 - 0.95 * p), gj_sky(t, 4))
    return pose, (0.4 * s(t), 1.2 + 0.5 * s(2 * t, -1.9), 0, -0.32 + 0.09 * s(2 * t, -1), 0.10 * s(t), 0.14 * s(t, 1.4))


def gj_idle(t):  # turns its face to look at things, first one side, then the other
    p = gj_pulse(2 * t)
    k = bump(t, 0.12, 0.48) - bump(t, 0.55, 0.92)
    pose = add(gj_ribs(t, 0.18, 1, 0.0, 0.22 - 0.10 * p), gj_hem(0.30 - 0.5 * p), gj_sky(t, 3))
    return pose, (0, 0.4 + 0.5 * s(t), 0, 0.03 * s(t, 1) - 0.06 * abs(k), 0.42 * k, 0.05 * s(t, 2) + 0.10 * k)


def gj_sleep(t):  # settled on the floor on its own ribbons like a lamp on a cushion
    b = s(t)
    pose = add(gj_hem(0.55 + 0.06 * b), gj_sky(0, 1))
    for q, (ax, sg) in {"F": (0, 1), "B": (0, -1), "R": (2, 1), "L": (2, -1)}.items():
        for k, a in enumerate((1.36, 0.16, -0.05)[:GJ_RIB[q][3]]):
            v = [0.0, 0.0, 0.0]
            v[ax] = sg * (a + 0.02 * b)
            pose[f"Rib{q}{k + 1}"] = tuple(v)
    for q, sg in (("F", 1), ("B", -1)):
        for r, sx in (("R", 1), ("L", -1)):
            pose[f"Str{q}1{r}"] = (sg * 0.95, 0, sx * 0.95)
            pose[f"Str{q}2{r}"] = (sg * 0.30 + 0.04 * b, 0, sx * 0.30)
    return pose, (0, GJ_BED + 0.16 * b, 0, 0.02, 0, 0.06 + 0.015 * b)


def gj_attack(t):  # swings up like an umbrella and closes over you, the galaxy racing
    rest = gj_swim(0)
    cock = (add(gj_ribs(0, 0, 1, -0.5, 0.05), gj_hem(-0.6)), (0, 0.2, 2.6, -0.50, 0, 0))
    open_ = (add(gj_ribs(0, 0, 1, -0.3, 0.85, 0.25), gj_hem(1.25), {"RibF1": (-0.9, 0, 0)}), (0, 5.4, -1.6, 1.05, 0, 0))
    shut = (add(gj_ribs(0, 0, 1, -0.2, 0.35, -0.75), gj_hem(-0.7)), (0, 3.6, -5.4, 0.75, 0, 0))
    pose, root = keys(t, (0, rest), (0.24, cock, ease_out), (0.30, cock), (0.44, open_, ease_out), (0.50, open_), (0.58, shut, ease_in), (0.68, shut), (1, rest))
    k = ring(t, 0.58, 4, 3.2)
    pose.pop("Arm1", None)
    pose = add(pose, gj_sky(t, 5), {f"Rib{q}{n + 1}": ((0, 0, 0.25 * k * (n + 1) / 2) if q in "RL" else (0.25 * k * (n + 1) / 2, 0, 0)) for q in "FBRL" for n in range(GJ_RIB[q][3])})
    return pose, (root[0] + 0.4 * tremble(t, 0.58, 0.72, 14), *root[1:])


def gj_wake(t):
    a, z = gj_sleep(0), gj_idle(0)
    jolt = (add(a[0], gj_hem(0.35)), (0, GJ_BED + 0.9, 0, 0.10, 0, -0.04))
    squash = (add(a[0], gj_hem(0.1)), (0, GJ_BED - 0.2, 0, 0.0, 0, 0))
    up = (add(gj_ribs(0, 0, 1, 0, 0.02), gj_hem(-0.8)), (0, 3.4, 0, 0.12, 0, 0))
    pose, root = keys(t, (0, a), (0.10, a), (0.17, jolt, ease_out), (0.27, squash), (0.32, squash), (0.50, up, ease_out), (0.76, z), (1, z))
    k = ring(t, 0.46, 3, 3)
    pose.pop("Arm1", None)
    pose = add(pose, gj_sky(t, 3), gj_hem(0.5 * k))
    return pose, (*root[:3], root[3] + 0.14 * k, 0.25 * k, root[5] + 0.12 * ring(t, 0.42, 3, 3))


guardian("Galaxy Jellyfish", galaxy_jellyfish(), P_GALAXY, paint_galaxy, clipset(
    "GalaxyJellyfishClips", (fr(77), gj_swim), (fr(37), gj_chase), (fr(125), gj_idle), (4.4, gj_sleep), (1.2, gj_attack), (1.5, gj_wake), 0.69), 22,
    [Eye("Bell", 3, 3, 6, 7, "front", white=(255, 255, 255), pupil=(26, 10, 70), shine=None)], EDGE)


# ================================================================ COSMIC MANTIS: a boxer in prism armour
def burst(cu, cv, r, n=8, deep=0.42, ph=0.0):
    """a comic-book star with n points"""
    pts = [(cu + (r if k % 2 == 0 else r * deep) * math.cos(PI * k / n + ph), cv + (r if k % 2 == 0 else r * deep) * math.sin(PI * k / n + ph)) for k in range(2 * n)]
    return pts


def shard(z, y, h, w, lean=0.5):
    """a crystal standing on the back"""
    return [(z - w / 2, y - 0.5), (z - w / 2 + lean * 0.4, y + h * 0.72), (z + lean, y + h), (z + w / 2 + lean * 0.3, y + h * 0.6), (z + w / 2, y - 0.5)]


SPEC = [(150, 60, 255), (60, 90, 255), (30, 200, 255), (60, 235, 120), (255, 226, 50), (255, 130, 30), (255, 50, 150)]
MT_PLATES = {"Chest": (0.5, 0), "Abd1": (2.0, 1), "Abd2": (3.0, 2), "Abd3": (4.0, 3), "Abd4": (5.0, 4)}  # which colour of the rainbow each plate starts with


def cosmic_mantis():
    b = [
        cube("Chest", (0, 5.7, 0), (6.67, 5.33, 7.33)),
        cube("Head", (0, 7.3, -4.9), (5.33, 4.33, 4.0), "Chest", (0, 7.0, -3.2)),
        cube("Abd1", (0, 5.8, 4.7), (7.67, 5.0, 3.67), "Chest", (0, 5.4, 3.1)),
        cube("Abd2", (0, 5.8, 7.8), (7.0, 4.67, 3.67), "Abd1", (0, 5.4, 6.2)),
        cube("Abd3", (0, 5.8, 10.8), (6.0, 4.0, 3.67), "Abd2", (0, 5.4, 9.2)),
        cube("Abd4", (0, 5.8, 13.6), (4.67, 3.33, 3.33), "Abd3", (0, 5.4, 12.2)),
        flat("Fan", "top", 5.8, [[(-1.4, 14.6), (1.4, 14.6), (1.9, 18.2), (0.0, 19.6), (-1.9, 18.2)], [(1.2, 14.6), (4.2, 15.4), (5.4, 18.4), (2.4, 18.8)], [(-1.2, 14.6), (-4.2, 15.4), (-5.4, 18.4), (-2.4, 18.8)],
                                 [(1.6, 14.4), (5.6, 14.0), (7.6, 16.2), (5.0, 17.0)], [(-1.6, 14.4), (-5.6, 14.0), (-7.6, 16.2), (-5.0, 17.0)]], (0, 5.6, 14.7), 0.8, "Abd4"),
        flat("CrestA", "side", 0, [shard(-1.6, 8.3, 3.4, 1.8, 0.9), shard(0.6, 8.3, 4.8, 2.0, 1.2), shard(2.4, 8.3, 2.8, 1.5, 0.9)], (0, 8.3, 0), 1.2, "Chest", glow=(150, 60, 255)),
        flat("CrestB", "side", 0, [shard(4.1, 8.2, 2.4, 1.4, 0.8), shard(5.5, 8.2, 3.6, 1.6, 1.0)], (0, 8.2, 4.7), 1.2, "Abd1", glow=(30, 190, 255)),
        flat("CrestC", "side", 0, [shard(7.2, 8.0, 2.0, 1.3, 0.7), shard(8.5, 8.0, 3.0, 1.5, 0.9)], (0, 8.0, 7.8), 1.2, "Abd2", glow=(60, 240, 90)),
        flat("CrestD", "side", 0, [shard(10.8, 7.7, 2.5, 1.5, 0.9)], (0, 7.7, 10.8), 1.2, "Abd3", glow=(255, 210, 30)),
        # the flash of a punch: two crossed stars that wait inside the chest and swing out in front of the fists
        flat("FlashT", "top", 5.9, [[(x, 0.6 + 1.35 * z) for x, z in burst(0, 0, 3.2, 8, 0.40)]], (0, 5.9, -7.4), 0.4, "Chest", glow=(255, 225, 70), light=0),
        flat("FlashF", "front", 0.1, [burst(0, 5.9, 2.5, 7, 0.45, 0.2)], (0, 5.9, -7.4), 0.4, "Chest", glow=(255, 120, 30)),
    ]
    b += two(cube("StalkR", (1.8, 10.2, -5.0), (1.0, 2.33, 1.0), "Head", (1.8, 9.3, -5.0)),
             cube("EyeR", (2.2, 12.9, -5.1), (3.67, 3.67, 3.67), "StalkR", (2.0, 11.2, -5.0)),
             flat("FeelR", "front", -3.3, [stroke([(1.6, 9.0), (4.4, 12.6), (6.6, 15.6), (9.2, 17.2)], 0.6, 0.4), ball(9.4, 17.2, 0.6)], (1.8, 9.1, -3.4), 0.5, "Head", glow=(255, 60, 200)),
             flat("ScaleR", "top", 7.0, [[(2.4, -6.2), (4.4, -7.6), (6.0, -9.8), (5.6, -10.6), (3.6, -9.6), (2.2, -7.6)]], (2.4, 7.0, -6.2), 0.6, "Head"),
             cube("UpperR", (4.7, 4.9, -4.0), (2.33, 2.33, 5.33), "Chest", (4.2, 4.9, -1.9)),
             cube("PistonR", (4.7, 7.2, -5.9), (1.33, 4.67, 1.33), "UpperR", (4.7, 5.0, -5.9)),
             cube("FistR", (4.7, 10.0, -6.0), (3.67, 3.67, 3.67), "PistonR", (4.7, 8.6, -5.9)))
    for k, z in enumerate((-1.8, 0.4, 2.6)):
        b += two(cube(f"Leg{k + 1}R", (4.0, 2.2, z), (1.0, 4.4, 1.0), "Chest", (3.3, 4.0, z)))
    return b


def prism(x, y, z, k, seed=0):
    """cut-glass facets in rainbow colours: k = position in the spectrum"""
    u, v = (z + y) / 2.2, (z - y + abs(x) * 0.9) / 2.2
    f = rnd3(math.floor(u), math.floor(v), math.floor(u + v), seed + 41)
    k = max(0.0, min(0.999, (k + 1.1 * (f - 0.4)) / 6))
    col = ramp(SPEC, k)
    return mix(col, (255, 255, 255), 0.38) if f > 0.80 else mix(col, (40, 16, 110), 0.30) if f < 0.26 else col


def paint_mantis(c, box, P):
    b = P["_b"][box]
    if box in MT_PLATES:
        k, n = MT_PLATES[box]
        skin(c, b, lambda x, y, z, i, j: prism(x, y, z, k, n))
        if c.face == "bottom":
            c.fill(P["belly"])
            c.stripes(P["groove"], 3, 1, vertical=False)
        elif c.side:
            c.rect(0, c.h - 5, c.w, 5, P["belly"])
            c.stripes(P["groove"], 3, 1, start=1, j0=c.h - 4)
            c.rect(0, c.h - 6, c.w, 1, P["trim"], True)  # the gilded hem of the plate
            for i in range(0, c.w, 4):
                c.rect(i, c.h - 5, 2, 1, P["trim"], True)
            c.col(-1, P["groove"])
            c.rect(-2, 0, 1, c.h - 6, P["white"], True)
        elif c.face == "top":
            c.row(-1, P["groove"])
            c.rect(0, c.h - 2, c.w, 1, P["white"], True)
        elif c.face == "front":
            c.rect(0, c.h - 6, c.w, 6, P["belly"])
            c.stripes(P["groove"], 3, 1, vertical=False, start=c.h - 5)
    elif box == "Head":
        skin(c, b, lambda x, y, z, i, j: prism(x, y, z, 0.7, 9))
        if c.face == "front":  # a clenched, confident grin with a gum shield
            c.rect(0, 6, c.w, c.h - 6, P["belly"])
            c.rect(2, 7, c.w - 4, 4, P["ink"])
            c.rect(3, 8, c.w - 6, 2, P["white"], True)
            for i in range(5, c.w - 4, 3):
                c.rect(i, 8, 1, 2, P["shield"], True)
            c.put(1, 6, P["ink"]), c.put(c.w - 2, 6, P["ink"])
            c.put(1, 7, P["ink"]), c.put(c.w - 2, 7, P["ink"])
            c.rect(0, 5, c.w, 1, P["trim"], True)
        elif c.side:
            c.rect(0, 6, c.w, c.h - 6, P["belly"])
            c.rect(0, 5, c.w, 1, P["trim"], True)
            c.rect(0, 7, 2, 1, P["ink"])
        elif c.face == "bottom":
            c.fill(P["belly"])
    elif box.startswith("Stalk"):
        c.fill(P["belly"])
        c.stripes(P["groove"], 3, 1, vertical=False)
    elif box.startswith("Eye"):
        c.gradient((120, 60, 230), (60, 30, 160)) if c.face != "top" else c.fill((150, 90, 255))
        c.border((60, 30, 160))
        outer = "right" if box.endswith("R") else "left"
        if c.face in ("front", outer):
            def eye():  # a mantis shrimp's eye: two halves with a band across, and it sees three of you
                x0, y0, w, h = 1, 1, 9, 9
                for j in range(h):
                    for i in range(w):
                        if (i in (0, w - 1)) and (j in (0, h - 1)):
                            continue
                        r = math.hypot(i - 4, j - 4)
                        c.put(x0 + i, y0 + j, (P["ey1"] if (i + j) % 2 else P["ey2"]) if r > 2.9 else P["ey1"], True)
                c.rect(x0, y0 + 3, w, 3, P["band"], True)
                c.rect(x0 + 3, y0 + 1, 3, 7, P["ink"], True)
                c.rect(x0 + 3, y0 + 3, 3, 3, P["shield"], True)
                c.rect(x0 + 4, y0 + 4, 1, 1, P["ink"], True)
                c.rect(x0 + 3, y0 + 1, 1, 2, P["white"], True)
            after_eyes(c, eye)
    elif box.startswith("Upper"):
        skin(c, b, lambda x, y, z, i, j: prism(x, y, z, 6.0, 3))
        if c.side:
            c.rect(0, c.h - 2, c.w, 2, P["belly"])
        if c.face == "top":
            c.rect(0, 0, c.w, 2, P["trim"], True)
    elif box.startswith("Piston"):
        c.fill(P["steel"])
        c.stripes(P["ink"], 3, 1, start=1, vertical=False)
        c.stripes(P["white"], 3, 1, start=2, vertical=False)
    elif box.startswith("Fist"):  # a glove: round, shiny, with a glowing knuckle bar
        c.gradient(P["glove1"], P["glove2"])
        if c.face in ("top", "bottom"):
            c.fill(P["glove1"] if c.face == "top" else P["glove2"])
        c.border(P["glove3"])
        for i, j in ((0, 0), (0, -1), (-1, 0), (-1, -1)):
            c.put(i, j, mul(P["glove3"], 0.7))
        if c.face == "top":  # (the knuckles look at you when the arm is stretched out)
            c.rect(2, 2, c.w - 4, c.h - 4, P["trim"], True)
            c.rect(4, 4, c.w - 8, c.h - 8, P["white"], True)
        elif c.face != "bottom":
            glint(c, 2, 2)
            c.rect(0, c.h - 2, c.w, 2, P["white"], True)
            c.rect(0, c.h - 2, c.w, 1, P["ink"])
    elif box.startswith("Leg"):
        c.gradient(P["glove1"], P["trim"])
    elif box.startswith("Scale"):
        c.fill(SPEC[2])
        rim(c, b, SPEC[1], False, 1, (150, 240, 255))
    elif box == "Fan":
        def fan(x, y, z, i, j):
            r = math.hypot(x, z - 13.0)
            if abs((math.atan2(x, z - 13.0) * 7.0) % 1 - 0.5) > 0.40:
                return P["ink"]
            return ramp([SPEC[5], SPEC[6], (200, 40, 220), SPEC[0], SPEC[2]], (r - 2.0) / 5.4 + dith(i, j, 0.08))
        skin(c, b, fan)
        rim(c, b, (120, 240, 255), True)


P_MANTIS = pal((110, 70, 240), (60, 30, 160), (52, 34, 116), (190, 160, 255), groove=(30, 18, 76), trim=(255, 214, 70), white=(255, 255, 255), ink=(24, 10, 56), shield=(255, 60, 170), steel=(168, 180, 214),
               ey1=(170, 255, 90), ey2=(70, 210, 90), band=(30, 200, 255), glove1=(255, 120, 40), glove2=(236, 40, 70), glove3=(180, 24, 80), lid=(100, 50, 210))


def mt_tail(curl, amp=0.0, f=1, t=0.0, side=0.0):
    """curl > 0 lifts the tail like a scorpion's"""
    out = {}
    for k, n in enumerate(("Abd1", "Abd2", "Abd3", "Abd4", "Fan")):
        out[n] = (-curl * (0.5, 0.8, 1.0, 1.1, 0.5)[k] + amp * (k + 1) / 5 * s(f * t, -0.75 * k), side * (0.6, 0.8, 1, 1, 0.6)[k], 0)
    return out


def mt_legs(t, amp, f=1, back=0.0, out=0.0):
    p = {}
    for k in range(3):
        for q, sg, o in (("R", 1, 0.0), ("L", -1, PI)):
            p[f"Leg{k + 1}{q}"] = (amp * s(f * t, o + 2.1 * k) - back, 0, sg * (0.22 + out))
    return p


def mt_eyes(ry=0.0, ly=None, rx=0.0, lx=None):
    """both eyes turn on their own"""
    return {"EyeR": (rx, ry, 0), "EyeL": (rx if lx is None else lx, ry if ly is None else ly, 0)}


def mt_arms(up=0.0, fore=0.0, fist=0.0, yaw=0.0):
    return both({"UpperR": (up, yaw, 0), "PistonR": (fore, 0, 0), "FistR": (fist, 0, 0)})


def mt_flash(k, spin=0.0):
    return {"FlashT": (spin, PI * k, 0), "FlashF": (0, PI * k, spin)}


def mt_feel(t, a=0.18, f=1, back=0.0):
    return {"FeelR": (a * s(f * t) - back, 0, -0.16 - 0.5 * a * s(f * t, 1)), "FeelL": (a * s(f * t, 0.9) - back, 0, 0.16 + 0.5 * a * s(f * t, 1.8))}


def mt_swim(t):  # rows along on its tail plates, dancing on its toes, guard up
    pose = add(mt_tail(0.10, 0.34, 2, t), mt_legs(t, 0.35, 2, 0.4), mt_arms(-0.12, 0.08), {"UpperR": (0.12 * s(2 * t), 0, 0), "UpperL": (0.12 * s(2 * t, PI), 0, 0)}, mt_feel(t, 0.2, 2, 0.2),
               mt_eyes(0.35 * s(t), 0.35 * s(t, 2.4), 0.15 * s(t, 1), 0.15 * s(t, 3)), {"Head": (0.05 * s(2 * t), 0, 0.04 * s(t)), "ScaleR": (0, 0, 0.2 * s(2 * t)), "ScaleL": (0, 0, -0.2 * s(2 * t))})
    return pose, (0.25 * s(t), 0.9 + 0.35 * s(2 * t, 1), 0, 0.04 * s(2 * t, 2), 0, 0.07 * s(t, 0.5))


def mt_chase(t):  # shadow-boxing at full speed
    r, l = max(0.0, s(2 * t)) ** 2, max(0.0, s(2 * t, PI)) ** 2
    pose = add(mt_tail(-0.02, 0.50, 2, t), mt_legs(t, 0.25, 4, 1.1), mt_feel(t, 0.25, 2, 0.9), mt_eyes(0, 0, 0.1), {
        "UpperR": (-0.25 + 0.30 * r, 0.10 * r, 0), "PistonR": (0.15 - 1.25 * r, 0, 0), "UpperL": (-0.25 + 0.30 * l, -0.10 * l, 0), "PistonL": (0.15 - 1.25 * l, 0, 0),
        "Head": (0.12 + 0.08 * s(4 * t), 0.10 * s(2 * t), 0), "ScaleR": (0, 0.3, 0.3 * s(4 * t)), "ScaleL": (0, -0.3, -0.3 * s(4 * t))})
    return pose, (0.3 * s(2 * t), 1.3 + 0.4 * s(4 * t), 0, -0.14 + 0.05 * s(4 * t, 1), 0.10 * s(2 * t), 0.09 * s(2 * t, 1))


def mt_idle(t):  # each eye goes its own way; then it punches its gloves together
    k = bump(t, 0.52, 0.86)
    q = k * (0.5 + 0.5 * math.cos(TAU * 7 * t)) if k > 0 else 0.0
    look = lambda ph: 0.95 * math.tanh(2.4 * s(t, ph)) * (1 - k)
    pose = add(mt_tail(0.42 + 0.05 * s(2 * t), 0.06, 1, t), mt_legs(t, 0.05, 1), mt_arms(-0.05 + 0.05 * s(2 * t), 0.05), mt_feel(t, 0.22, 2), mt_eyes(look(0.4), look(2.9), 0.25 * s(2 * t, 1) * (1 - k), 0.25 * s(2 * t, 3) * (1 - k)), {
        "PistonR": (-0.75 * k, 0, 0.42 * k + 0.22 * q), "PistonL": (-0.75 * k, 0, -0.42 * k - 0.22 * q), "Head": (0.06 * s(2 * t) - 0.10 * k, 0.10 * s(t) * (1 - k), 0.08 * s(t, 1))})
    return pose, (0, 0.22 * s(2 * t), 0, 0.02 * s(2 * t, 1), 0.05 * s(t), 0)


def mt_sleep(t):  # curled up on its gloves, one eye keeps half a watch
    b = s(t)
    pose = add(mt_tail(-0.01, 0.01, 1, t, 0.30), mt_legs(0, 0, 1, 0, 1.15), {"UpperR": (-0.42, 0.42, 0), "UpperL": (-0.42, -0.42, 0), "PistonR": (-1.12, 0, 0), "PistonL": (-1.12, 0, 0), "Head": (-0.30 + 0.05 * b, 0, 0.06),
               "StalkR": (-0.42, 0, -0.35), "StalkL": (-0.42, 0, 0.42), "EyeR": (-0.10 + 0.03 * b, 0, 0), "EyeL": (-0.10, 0.25 * s(t, 1), 0), "ScaleR": (0, 0, -0.3), "ScaleL": (0, 0, 0.3)}, mt_feel(t, 0.04, 1, -0.6))
    return pose, (0, -2.75 + 0.12 * b, 0, 0.02, 0, 0)


def mt_attack(t):  # one ... two!
    rest = mt_swim(0)
    G = {"UpperR": (0.95, 0.1, 0), "PistonR": (0.75, 0, 0)}
    g = {"UpperL": (0.35, -0.1, 0), "PistonL": (0.35, 0, 0)}
    coil = (add(mt_tail(0.55), mt_legs(0, 0, 1, -0.3), G, g, mt_eyes(0, 0, -0.15), {"Head": (-0.18, 0, 0)}), (0, -0.4, 3.4, 0.10, -0.42, 0))
    one = (add(mt_tail(0.05), mt_legs(0, 0, 1, 0.7), {"UpperR": (0.05, 0.36, 0), "PistonR": (-1.62, 0, 0), "UpperL": (0.95, -0.1, 0), "PistonL": (0.75, 0, 0)}, {"Head": (0.05, -0.2, 0)}), (0, 1.0, -2.6, -0.06, 0.36, 0.06))
    mid = (add(mt_tail(0.25), mt_legs(0, 0, 1, 0.2), {"UpperR": (0.35, 0.2, 0), "PistonR": (-0.5, 0, 0), "UpperL": (1.05, -0.1, 0), "PistonL": (0.85, 0, 0)}, {"Head": (0.0, 0.1, 0)}), (0, 1.2, -1.6, 0.05, 0.42, 0))
    two_ = (add(mt_tail(-0.12), mt_legs(0, 0, 1, 1.0), {"UpperL": (0.05, -0.36, 0), "PistonL": (-1.62, 0, 0), "UpperR": (0.2, 0.1, 0), "PistonR": (0.1, 0, 0)}, {"Head": (0.12, 0.2, 0)}), (0, 0.9, -5.6, -0.12, -0.38, -0.08))
    pose, root = keys(t, (0, rest), (0.24, coil, ease_out), (0.30, coil), (0.355, one, ease_in), (0.41, one), (0.48, mid), (0.53, two_, ease_in), (0.64, two_), (1, rest))
    k = max(gate(t, 0.36, 0.42, 0.02), gate(t, 0.535, 0.64, 0.02))
    q = ring(t, 0.53, 4, 3.4)
    return add(pose, mt_flash(k, 0.4 * k * s(6 * t)), {"EyeR": (0.5 * q, 0, 0.3 * q), "EyeL": (0.5 * q, 0, -0.3 * q), "FeelR": (0.6 * q, 0, 0), "FeelL": (0.6 * q, 0, 0), "Fan": (0.4 * q, 0, 0)}), (root[0], root[1] + 0.25 * q, *root[2:])


def mt_wake(t):  # one eye pops up, then the other, then the guard
    a, z = mt_sleep(0), mt_idle(0)
    up = (add(mt_tail(0.75), mt_legs(0, 0, 1, 0, 0.2), mt_arms(0.55, 0.35), mt_eyes(0, 0, 0.2), {"Head": (0.28, 0, 0)}), (0, 2.6, 0.6, 0.22, 0, 0))
    pose, root = keys(t, (0, a), (0.34, a), (0.50, up, ease_out), (0.58, up), (0.76, z), (1, z))
    e1, e2 = back_out((t - 0.06) / 0.07), back_out((t - 0.17) / 0.07)
    left = 1 - smooth((t - 0.34) / 0.16)
    for q, e, sz in (("L", e1, 0.42), ("R", e2, -0.35)):
        if t < 0.5:
            pose["Stalk" + q] = (-0.42 * (1 - e) * left, 0, sz * (1 - e) * left)
    pose = add(pose, {"EyeL": (0, 0.7 * bump(t, 0.10, 0.30), 0), "EyeR": (0, -0.7 * bump(t, 0.20, 0.36), 0)})
    k = ring(t, 0.50, 3.5, 3)
    return add(pose, {"EyeR": (0.3 * k, 0, 0.2 * k), "EyeL": (0.3 * k, 0, -0.2 * k), "PistonR": (0.3 * k, 0, 0), "PistonL": (0.3 * k, 0, 0), "Fan": (0.4 * k, 0, 0)}), root


guardian("Cosmic Mantis", cosmic_mantis(), P_MANTIS, paint_mantis, clipset(
    "CosmicMantisClips", (1.6, mt_swim), (0.9, mt_chase), (4.4, mt_idle), (4.2, mt_sleep), (1.1, mt_attack), (1.4, mt_wake), 0.58), 24,
    [Eye(n, 1, 1, 9, 9, f, white=(170, 255, 90), pupil=(24, 10, 56), shine=None) for n, fs in (("EyeR", ("front", "right")), ("EyeL", ("front", "left"))) for f in fs], EDGE)


# ================================================================ STAR EATER (the last boss): it ate a galaxy and is still hungry
def tusks(spots, y, up=True, fat=0.62):
    """teeth on a gum line: spots = [(u, height)]"""
    sg = 1 if up else -1
    return [[(u - fat * (0.7 + 0.12 * h), y), (u + fat * (0.7 + 0.12 * h), y), (u + 0.12, y + sg * h), (u - 0.12, y + sg * h)] for u, h in spots]


def planet(u, v, r, bite=None, ring_=0.0):
    """a planet with a bite taken out of it (and maybe a ring)"""
    core = ball(u, v, r)

    def f(a, b_):
        if core(a, b_):
            return bite is None or math.dist((a, b_), (u + 1.05 * r * math.cos(bite), v + 1.05 * r * math.sin(bite))) > 0.72 * r
        x, y = a - u, b_ - v
        x, y = x * 0.94 + y * 0.34, -x * 0.34 + y * 0.94
        return bool(ring_) and (x / (r * ring_)) ** 2 + (y / (r * 0.42)) ** 2 <= 1 and abs(x) > r * 0.9
    m = r * max(1.0, ring_) + 0.4
    f.box = (u - m, u + m, v - m, v + m)
    return f


def links(p, q, n):
    """a chain of n links from p to q"""
    out, hole = [], []
    for k in range(n):
        c = [p[a] + (q[a] - p[a]) * (k + 0.5) / n for a in (0, 1)]
        r = math.dist(p, q) / n / 2
        out.append(ball(*c, r + 0.12) if k % 2 == 0 else stroke([(c[0] - (q[0] - p[0]) / n * 0.6, c[1] - (q[1] - p[1]) / n * 0.6), (c[0] + (q[0] - p[0]) / n * 0.6, c[1] + (q[1] - p[1]) / n * 0.6)], 0.62))
        if k % 2 == 0:
            hole.append(ball(*c, 0.34))
    return out, hole


def wild(cu, cv, r0, spikes):
    """wind-blown hair: spikes = [(angle in degrees, length)] round a centre"""
    pts = []
    for k, (a, l) in enumerate(spikes):
        a = math.radians(a)
        pts += [(cu + r0 * math.cos(a - 0.10), cv + r0 * math.sin(a - 0.10)), (cu + l * math.cos(a + 0.10), cv + l * math.sin(a + 0.10))]
    return pts + [(cu, cv)]


SE_CROWN = {  # planet: x, y, z, radius, where its chain starts, bite, ring
    "A": (0.0, 23.9, -8.6, 2.5, (0.0, 16.3), None, 1.9),
    "BR": (5.6, 21.6, -7.4, 1.95, (3.8, 16.3), 0.6, 0), "BL": (-5.6, 21.6, -7.4, 1.95, (-3.8, 16.3), 2.3, 0),
    "CR": (10.2, 18.0, -9.4, 1.8, (6.3, 15.0), -0.3, 0), "CL": (-10.2, 18.0, -9.4, 1.8, (-6.3, 15.0), 3.6, 0)}


def star_eater():
    b = [
        cube("Chest", (0, 8.0, 0), (11.33, 10.0, 9.0)),
        cube("Skull", (0, 12.77, -8.2), (13.33, 7.33, 8.67), "Chest", (0, 10.6, -4.0)),
        cube("Snout", (0, 10.9, -14.3), (11.0, 3.67, 5.0), "Skull", (0, 11, -12.0)),
        cube("Jaw", (0, 5.5, -11.0), (14.67, 3.67, 15.33), "Chest", (0, 6.6, -4.4)),
        flat("GalaxyA", "front", -5.5, [spiral(0, 8.7, 4.4, 2, 3.4, 0.50, 0.8)], (0, 8.7, -5.5), 0.6, "Chest", glow=(40, 210, 255), light=26),
        flat("GalaxyB", "front", -5.2, [spiral(0, 8.7, 4.5, 2, 3.4, 0.42, 0.8, 0.5)], (0, 8.7, -5.2), 0.6, "Chest", glow=(255, 50, 200)),
        flat("Core", "front", -5.9, [ball(0, 8.7, 1.15)], (0, 8.7, -5.9), 1.0, "Chest", glow=(255, 200, 60)),
        flat("Flare", "front", 0.3, [spiral(0, 8.4, 4.7, 3, 3.2, 0.40, 1.5)], (0, 8.4, -5.6), 0.5, "Chest", glow=(255, 190, 40), light=0),
        flat("TeethUF", "front", -16.6, [rect(-5.2, 5.2, 9.0, 9.7)] + tusks([(-4.5, 3.4), (-2.7, 2.0), (-0.9, 2.6), (0.9, 2.0), (2.7, 2.6), (4.5, 3.4)], 9.2, False), (0, 9.3, -16.6), 0.6, "Snout"),
        flat("TeethJF", "front", -18.3, [rect(-7.0, 7.0, 6.9, 7.6)] + tusks([(-6.2, 6.4), (-3.9, 2.6), (-1.8, 1.9), (0.4, 2.7), (2.3, 1.9), (4.0, 2.6), (6.2, 6.4)], 7.3), (0, 7.2, -18.3), 0.7, "Jaw"),
        flat("ManeT", "side", 0, [[(-7.5, 14.4), (-7.0, 16.6), (-4.6, 16.0), (-2.6, 19.8), (-1.0, 16.6), (1.4, 20.4), (2.4, 16.4), (5.6, 19.0), (5.6, 15.2), (8.8, 16.2), (7.6, 12.4), (4.2, 12.4), (4.0, 12.6), (-3.6, 12.6), (-4, 14.4)]], (0, 13.0, 0), 1.6, "Chest", step=2),
        cube("Body2", (0, 7.9, 7.0), (9.33, 8.33, 6.67), "Chest", (0, 7.9, 4.2)),
        cube("Body3", (0, 7.9, 12.6), (7.0, 6.33, 6.0), "Body2", (0, 7.9, 9.9)),
        cube("Body4", (0, 8.0, 17.3), (4.33, 4.33, 5.0), "Body3", (0, 8.0, 15.0)),
        flat("Tail", "side", 0, [[(18.8, 6.6), (18.8, 9.4), (20.6, 11.2), (21.6, 14.6), (24.4, 17.4), (29.0, 18.4), (26.2, 15.6), (24.9, 12.4), (24.4, 9.4), (24.3, 7.0), (24.7, 4.2), (25.8, 1.6), (28.0, -0.6), (24.0, 0.2), (21.6, 2.4), (20.6, 5.2)]], (0, 8.0, 19.4), 1.0, "Body4", step=2),
        flat("TailStar", "side", 0, [star(27.6, 8.7, 1.0, 2.6)], (0, 8.7, 24.4), 1.0, "Tail", glow=(255, 200, 60), light=12),
    ]
    for n, (x, y, z, r, foot, bite, ring_) in SE_CROWN.items():
        d = math.dist((x, y), foot)
        top = (x + (foot[0] - x) * r * 0.8 / d, y + (foot[1] - y) * r * 0.8 / d)
        ls, holes = links(foot, top, 3 if n != "A" else 5)
        b.append(flat("Chain" + n, "front", z, ls, (foot[0], foot[1], z), 0.6, "Skull", cut=holes, glow=(255, 190, 50)))
        b.append(flat("Planet" + n, "front", z, [planet(x, y, r, bite, ring_)], (*top, z), 2 * r * 0.86, "Chain" + n))
    b += two(flat("TeethUR", "side", 6.2, [rect(-12.2, -5.2, 9.1, 9.6)] + tusks([(-11.4, 2.4), (-9.6, 1.8), (-7.8, 2.2), (-6.2, 1.6)], 9.2, False), (6.2, 9.3, -8.6), 0.6, "Skull"),
             flat("TeethJR", "side", 7.1, [rect(-17.4, -5.6, 6.9, 7.6)] + tusks([(-15.6, 3.0), (-13.6, 2.0), (-11.6, 2.8), (-9.6, 1.8), (-7.6, 2.4)], 7.3), (7.1, 7.2, -11), 0.6, "Jaw"),
             flat("ManeR", "front", -3.1, [wild(1.6, 9.4, 7.0, [(-62, 9.5), (-40, 13.2), (-18, 12.2), (4, 14.6), (26, 13.0), (48, 13.6), (70, 11.6)])], (5.0, 9.6, -3.1), 1.2, "Chest", step=2),
             flat("FinR", "top", 4.4, [[(5.0, -3.6), (8.6, -4.4), (13.2, -2.6), (17.4, 1.6), (19.6, 6.4), (16.6, 4.6), (16.2, 7.6), (13.4, 4.8), (12.2, 7.4), (10.2, 4.0), (8.4, 5.4), (7.4, 2.4), (5.0, 2.2)]], (5.4, 4.4, -1.0), 1.0, "Chest", step=2))
    return b


def paint_eater(c, box, P):
    b = P["_b"][box]
    top, bk, hi, mid = P["top"], P["back"], P["hi"], P["mid"]

    def hide(x, y, z, i, j):
        """night-blue hide with nebula clouds, stars and glowing cracks"""
        q = noise(abs(x), y, z, 3.4, 31)
        crack = abs(noise(abs(x) + 9, y, z, 2.6, 17) - 0.5)
        if crack < 0.022 and q > 0.40:
            return P["crack"], True
        r = rnd3(round(x * 3), round(y * 3), round(z * 3), 5)
        if r > 0.985:
            return P["star"], True
        if r > 0.975:
            return P["star2"], True
        return hi if q > 0.68 else mid if q > 0.56 else bk if q < 0.36 else top

    def void(x, y, z, i, j):
        r = rnd3(round(x * 3), round(y * 3), round(z * 3), 6)
        q = noise(x, y, z, 2.4, 51)
        return ((255, 255, 255), True) if r > 0.978 else (P["star2"], True) if r > 0.955 else ((P["void2"], True) if q > 0.60 else (P["void"], True))
    if box in ("Chest", "Body2", "Body3", "Body4"):
        skin(c, b, hide)
        if c.face == "bottom":
            c.fill(P["belly"])
            c.stripes(P["groove"], 4, 1, vertical=False)
        elif c.side:
            h = {"Chest": 9, "Body2": 7, "Body3": 5, "Body4": 4}[box]
            for i in range(c.w):  # glowing ribs come up from the belly
                n = h + (3 if i % 5 == 2 else 1 if i % 5 in (1, 3) else -1)
                for j in range(c.h - n, c.h):
                    c.put(i, j, P["rib"] if i % 5 == 2 else P["belly"] if i % 5 in (1, 3) else P["groove"], i % 5 == 2)
            c.row(0, hi)
            c.row(1, mix(hi, top, 0.5))
        elif c.face == "front" and box == "Chest":  # the back of its throat
            skin(c, b, void)
        elif c.face == "top":
            c.col(0, hi), c.col(-1, hi)
    elif box in ("Skull", "Snout"):
        skin(c, b, hide)
        if c.face == "bottom":
            skin(c, b, void)
            c.rect(0, 0, 2, c.h, P["gum"]), c.rect(c.w - 2, 0, 2, c.h, P["gum"])
            for j in range(3, c.h, 4):  # ridges of the palate
                c.rect(4, j, c.w - 8, 1, P["gum"])
        elif c.face != "top":
            c.row(0, hi)
            c.row(1, mix(hi, top, 0.5))
            c.rect(0, c.h - 2, c.w, 2, P["gum"])
            c.rect(0, c.h - 3, c.w, 1, P["lip"])
        if box == "Snout" and c.face == "front":
            for x0 in (12, c.w - 14):  # nostrils with a glow deep inside
                c.rect(x0, 2, 2, 3, P["void"], True)
                c.put(x0, 4, P["rib"], True)
            for q in range(3):  # a snarl
                c.rect(15, 1 + 2 * q, c.w - 30, 1, bk)
        if box == "Skull" and c.face == "front":  # heavy brows that meet above the nose
            def brows():
                for a, n, j0 in ((-1, 9, 2), (10, 7, 2)):  # over the big eyes and over the small ones
                    for q in range(n):
                        for i in (a + q, c.w - 1 - a - q):
                            for j in range(j0, j0 + 2 + q // 3):
                                if 0 <= i < c.w:
                                    c.put(i, j, hi if j == j0 else P["lip"])
            after_eyes(c, brows)
        if c.face == "top":
            c.border(hi)
            if box == "Skull":
                for q in range(4):
                    c.rect(c.w // 2 - 5 + q, 4 + 4 * q, 10 - 2 * q, 1, P["crack"], True)
    elif box == "Jaw":
        skin(c, b, hide)
        if c.face == "top":
            skin(c, b, void)
            c.rect(0, 0, c.w, 2, P["gum"]), c.rect(0, 0, 2, c.h, P["gum"]), c.rect(c.w - 2, 0, 2, c.h, P["gum"])
            m = c.w // 2
            for j in range(8, c.h):  # a tongue like the Milky Way
                w = min(9, 3 + (j - 8) // 2)
                for i in range(m - w, m + w):
                    k = abs(i - m) / w
                    c.put(i, j, P["tongue"] if k < 0.75 else P["tongue2"])
                    if rnd3(i, j, 3, 9) > 0.93:
                        c.put(i, j, (255, 240, 255), True)
                c.rect(m - 1, j, 2, 1, P["tongue2"])
        elif c.face == "bottom":
            c.fill(P["belly"])
            c.stripes(P["groove"], 4, 1, vertical=False)
        else:
            c.row(0, P["gum"])
            c.row(1, P["lip"])
            c.row(2, hi)
            for i in range(c.w):
                if i % 5 == 2:
                    c.rect(i, c.h - 4, 1, 4, P["rib"], True)
                elif i % 5 in (1, 3):
                    c.rect(i, c.h - 3, 1, 3, P["belly"])
    elif box.startswith("Teeth"):
        up = box[5] == "J"

        def ivory(x, y, z, i, j):
            k = (y - 7.6) / 4.5 if up else (9.0 - y) / 3.2
            if k < 0.0:
                return P["gum"]
            return ramp([P["bone3"], P["bone2"], P["bone"], P["bone"]], k), True
        skin(c, b, ivory)
    elif box.startswith("Mane"):
        cx, cy = (0.0, 10.5)

        def dust(x, y, z, i, j):
            r = math.hypot(x, y - 9.4) if box != "ManeT" else y - 6.0
            k = (r - 7.0) / 7.4
            if rnd3(i, j, 1, 12) > 0.955:
                return (255, 255, 255), True
            return ramp([P["m1"], P["m1"], P["m2"], P["m3"], P["m4"]], k + dith(i, j, 0.12)), k > 0.3
        skin(c, b, dust)
        rim(c, b, P["m5"], True)
    elif box.startswith("Fin"):
        def web(x, y, z, i, j):
            r = math.hypot(abs(x) - 5, z + 2)
            a = math.atan2(z + 2, abs(x) - 5) * 7
            if abs(a % 1 - 0.5) > 0.38 and r > 2:
                return P["m2"], True
            return ramp([top, mid, P["m1"], P["m2"], P["m3"]], r / 15 + dith(i, j, 0.10))
        skin(c, b, web)
        rim(c, b, P["m5"], True)
        if c.face == "top":
            skin(c, b, lambda x, y, z, i, j: ((255, 255, 255), True) if rnd3(i, j, 1, 4) > 0.985 else None)
    elif box == "Tail":
        skin(c, b, lambda x, y, z, i, j: ramp([top, P["m1"], P["m2"], P["m3"], P["m4"]], abs(y - 8.4) / 9.5 + dith(i, j, 0.1)))
        rim(c, b, P["m5"], True)
    elif box.startswith("Planet"):
        n = box[6:]
        x0, y0, z0, r, foot, bite, ring_ = SE_CROWN[n]
        c1, c2, c3 = {"A": ((255, 190, 90), (240, 130, 60), (255, 230, 160)), "BR": ((70, 200, 90), (40, 130, 240), (240, 250, 255)), "BL": ((236, 80, 60), (170, 40, 60), (255, 150, 90)),
                      "CR": ((150, 230, 255), (80, 160, 240), (255, 255, 255)), "CL": ((190, 110, 255), (120, 60, 210), (240, 180, 255))}[n]

        def world(x, y, z, i, j):
            u, v = x - x0, y - y0
            d = math.hypot(u, v)
            if ring_ and d > r:
                return ((130, 240, 255), True) if abs(-u * 0.34 + v * 0.94) < 0.35 else ((255, 90, 210), True)
            if ring_ and abs(v * 0.94 - u * 0.34 + 0.35) < 0.45:
                return (130, 240, 255), True  # the ring passes in front
            if bite is not None:
                k = math.dist((u, v), (1.05 * r * math.cos(bite), 1.05 * r * math.sin(bite))) - 0.72 * r
                if k < 1.0:
                    return (P["core1"], True) if k < 0.36 else (P["core2"], True) if k < 0.68 else mul(c2, 0.6)
            if n == "A":
                w = (v * 0.94 - u * 0.34) * 1.5
                return (c1, c2, c3)[math.floor(w) % 3]
            q = noise(x, y, 3, 1.1, 60 + ord(n[0]))
            return c3 if q > 0.66 else c1 if q > 0.46 else c2
        skin(c, b, world)


P_EATER = pal((84, 56, 190), (50, 32, 130), (170, 120, 255), (140, 100, 250), mid=(104, 64, 214), groove=(66, 34, 140), rib=(90, 235, 255), crack=(90, 225, 255), star=(255, 255, 255), star2=(255, 190, 90),
              void=(20, 6, 48), void2=(64, 14, 98), gum=(255, 60, 160), lip=(30, 14, 84), tongue=(236, 60, 190), tongue2=(150, 30, 160), bone=(255, 252, 236), bone2=(255, 226, 170), bone3=(236, 160, 120),
              m1=(120, 40, 220), m2=(200, 40, 220), m3=(255, 70, 180), m4=(255, 150, 90), m5=(255, 120, 225), _twin=("Mane", "Tail", "Teeth", "Planet"), core1=(255, 236, 110), core2=(255, 120, 40), lid=(60, 38, 150))


def se_body(t, side=0.0, up=0.0, f=1, lag=0.85, lift=0.0, bend=0.0):
    out = {}
    for k, n in enumerate(("Body2", "Body3", "Body4", "Tail", "TailStar")):
        g = (0.35, 0.7, 1.0, 1.3, 0.6)[k]
        out[n] = (-lift * g + up * g * s(f * t, -lag * k), bend * g + side * g * s(f * t, 0.6 - lag * k), 0)
    return out


def se_fins(up, amp=0.0, f=1, t=0.0, sweep=0.0, tilt=0.0):
    return both({"FinR": (tilt + 0.5 * amp * s(f * t, 1.2), -sweep, up + amp * s(f * t))})


def se_crown(t, a=0.10, f=1, lean=0.0, spread=0.0):
    """the planets sway after the head; lean > 0 = left behind (backwards), spread = apart"""
    out = {}
    for k, n in enumerate(SE_CROWN):
        sx = {"R": 1, "L": -1}.get(n[-1], 0)
        out["Chain" + n] = (lean + a * s(f * t, -0.7 - 0.9 * k), 0, -sx * spread + 0.8 * a * s(f * t, 1.1 * k))
        out["Planet" + n] = (0.5 * lean + 1.3 * a * s(f * t, -1.7 - 0.9 * k), 0.8 * a * s(f * t, k), 0.9 * a * s(f * t, 1.1 * k - 1.0))
    return out


def se_mane(open_=0.0, a=0.06, f=1, t=0.0):
    """open > 0 swings the mane forward round the face like a collar, < 0 lays it back along the body"""
    return add(both({"ManeR": (0.5 * a * s(f * t, 1), open_ + a * s(f * t), 0)}), {"ManeT": (0.5 * open_, 0, a * s(f * t, 0.7))})


def se_galaxy(t, steps, wob=0.0):
    a = turn(t, steps, TAU / 2)
    return {"GalaxyA": (0, 0, a), "GalaxyB": (0, 0, a), "Core": (0, 0, wob)}


def se_flare(k, spin=0.0):
    return {"Flare": (0, PI * k, spin)}


def se_swim(t):  # a moon-sized thing that is in no hurry at all
    pose = add(se_body(t, 0.26, 0.10), se_fins(-0.05, 0.26, 1, t, 0.10), se_crown(t, 0.10), se_mane(-0.10, 0.07, 1, t), se_galaxy(t, 1), {
        "Skull": (0.12 + 0.03 * s(t, 1), -0.08 * s(t, 0.2), 0), "Jaw": (-0.22 - 0.05 * s(t), -0.05 * s(t, 0.2), 0)})
    return pose, (0.3 * s(t, 1), 0.9 * s(t, -0.4), 0, 0.03 * s(t, 1.1), 0.07 * s(t, 3.4), 0.04 * s(t, 2))


def se_chase(t):
    pose = add(se_body(t, 0.42, 0.14, 2), se_fins(-0.05, 0.42, 2, t, 0.42), se_crown(t, 0.16, 2, -0.42), se_mane(-0.42, 0.10, 2, t), se_galaxy(t, 3), {
        "Skull": (0.36 + 0.10 * s(2 * t, 1), -0.10 * s(2 * t, 0.2), 0.04 * s(2 * t)), "Jaw": (-0.58 - 0.16 * s(2 * t), 0, 0)})
    return pose, (0.4 * s(2 * t, 1), 1.6 + 0.8 * s(2 * t, -0.4), 0, 0.02 + 0.05 * s(2 * t, 1.1), 0.12 * s(2 * t, 3.4), 0.08 * s(2 * t, 2))


def se_idle(t):  # looks for something to eat, licks up a little starlight, yawns
    y = bump(t, 0.52, 0.86)
    look = 0.30 * s(t, 0.2) * (1 - y)
    pose = add(se_body(t, 0.20, 0.06, 1, 0.85, 0.06, -0.10), se_fins(-0.12, 0.14, 1, t), se_crown(t, 0.09, 2, -0.30 * y, 0.06), se_mane(0.05 + 0.34 * y, 0.05, 2, t), se_galaxy(t, 2), {
        "Skull": (0.06 + 0.04 * s(2 * t) + 0.42 * y, look, 0.06 * s(t)), "Jaw": (-0.14 - 0.04 * s(2 * t) - 0.62 * y, 0.8 * look, 0.05 * y * s(6 * t))})
    return pose, (0, 0.6 * s(t) + 2.6 * y, 0, 0.02 * s(t, 1) + 0.05 * y, 0.05 * s(t, 0.2), 0.02 * s(t))


def se_sleep(t):  # its crown has slipped off its head and lies about like marbles
    b = s(t)
    pose = add(se_body(t, 0.012, 0, 1, 0.8, 0.075, 0.30), se_fins(-0.10, 0.02, 1, t, 0.55), se_mane(-0.55, 0.02, 1, t), se_galaxy(0, 1), {
        "Skull": (-0.055 + 0.025 * b, 0, 0), "Jaw": (0.0, 0, 0)})
    for n, (x, y, z) in {"A": (0.95, 0.0, 0.35), "BR": (0.95, 0, -0.62), "BL": (1.05, 0, 0.55), "CR": (0.35, 0, -0.95), "CL": (0.25, 0, 1.05)}.items():
        pose["Chain" + n] = (x + 0.02 * b, y, z)
        pose["Planet" + n] = (0.30 + 0.03 * s(t, 1), 0, 0.5 * z)
    return pose, (0, -3.35 + 0.16 * b, 0, 0.0, 0, 0)


def se_attack(t):  # draws back; the jaw opens far too wide and the galaxy blazes; SNAP
    rest = se_swim(0)
    back = (add(se_body(0, 0, 0, 1, 0.8, 0.10, 0.22), se_fins(0.42, 0, 1, 0, -0.10), se_crown(0, 0, 1, 0.42), se_mane(-0.60, 0), {"Skull": (-0.10, 0, 0), "Jaw": (0.02, 0, 0)}), (0, 1.2, 5.4, -0.12, 0.10, 0))
    gape = (add(se_body(0, 0, 0, 1, 0.8, -0.10, -0.05), se_fins(0.55, 0, 1, 0, 0.45, 0.3), se_crown(0, 0, 1, -0.75, 0.25), se_mane(0.62, 0), {"Skull": (0.98, 0, 0), "Jaw": (-1.22, 0, 0)}), (0, 3.6, -3.6, 0.14, 0, 0))
    more = (add(gape[0], {"Skull": (0.14, 0, 0), "Jaw": (-0.18, 0, 0)}), (0, 3.9, -4.6, 0.18, 0, 0))
    snap = (add(se_body(0, 0, 0, 1, 0.8, 0.24, 0.0), se_fins(-0.50, 0, 1, 0, 0.70), se_crown(0, 0, 1, 0.72), se_mane(-0.35, 0), {"Skull": (-0.12, 0, 0), "Jaw": (0.04, 0, 0)}), (0, 0.6, -9.6, -0.16, 0, 0))
    pose, root = keys(t, (0, rest), (0.22, back, ease_out), (0.28, back), (0.42, gape, lambda k: back_out(k, 1.2)), (0.54, more), (0.595, snap, ease_in), (0.70, snap), (1, rest))
    k = ring(t, 0.595, 4, 3.2)
    f = gate(t, 0.40, 0.565, 0.03)
    q = tremble(t, 0.40, 0.57, 16)
    pose = add(pose, se_galaxy(t, 6), se_flare(f, turn(t, 9, TAU / 3) if f > 0.5 else 0.0), {
        "Skull": (0.03 * q, 0.10 * k, 0.06 * k), "Jaw": (-0.04 * q, 0.10 * k, 0.05 * k), "Tail": (0, 0.35 * k, 0), "Body4": (0, 0.25 * k, 0), "ManeR": (0, 0.4 * k, 0), "ManeL": (0, -0.4 * k, 0)})
    for j, n in enumerate(SE_CROWN):  # the planets whip round and rattle
        w = ring(t, 0.585 + 0.012 * j, 3.5, 2.8)
        pose = add(pose, {"Chain" + n: (0.45 * w, 0, 0.30 * w * (-1) ** j), "Planet" + n: (0.7 * w, 0, 0.5 * w)})
    return pose, (root[0] + 0.35 * q, root[1] + 0.3 * k, root[2], root[3] + 0.05 * k, root[4], root[5] + 0.07 * k)


def se_wake(t):  # one twitch, then the crown leaps back onto its head and it ROARS
    a, z = se_sleep(0), se_idle(0)
    stir = (add(a[0], {"Skull": (0.16, 0, 0.05), "Jaw": (-0.06, 0, 0), "ManeR": (0, 0.2, 0), "ManeL": (0, -0.2, 0)}), (0, -2.8, 0, 0.0, 0, 0))
    rise = (add(se_body(0, 0, 0, 1, 0.8, 0.05, 0.12), se_fins(-0.45, 0, 1, 0, 0.2), se_crown(0, 0, 1, 0.35, -0.1), se_mane(-0.5, 0), {"Skull": (-0.14, 0, 0), "Jaw": (0.02, 0, 0)}), (0, 1.0, 1.6, -0.12, 0, 0))
    roar = (add(se_body(0, 0, 0, 1, 0.8, -0.08, -0.05), se_fins(0.50, 0, 1, 0, 0.1), se_crown(0, 0, 1, -0.30, 0.30), se_mane(0.60, 0), {"Skull": (0.72, 0, 0), "Jaw": (-0.92, 0, 0)}), (0, 3.6, -1.6, 0.24, 0, 0))
    pose, root = keys(t, (0, a), (0.07, a), (0.13, stir, ease_out), (0.20, stir), (0.36, rise), (0.41, rise), (0.51, roar, lambda k: back_out(k, 1.4)), (0.70, roar), (0.88, z), (1, z))
    q = tremble(t, 0.50, 0.72, 15)
    for n in ("GalaxyA", "GalaxyB", "Core"):
        pose.pop(n, None)
    pose = add(pose, se_galaxy(t, 4), {"Skull": (0.03 * q, 0.05 * q, 0), "Jaw": (-0.05 * q, 0.04 * q, 0), "ManeR": (0, 0.08 * q, 0), "ManeL": (0, 0.08 * q, 0)})
    for j, n in enumerate(SE_CROWN):
        w = ring(t, 0.33 + 0.02 * j, 4, 3)
        pose = add(pose, {"Chain" + n: (0.30 * w, 0, 0.22 * w * (-1) ** j), "Planet" + n: (0.4 * w, 0, 0.4 * w)})
    return pose, (root[0] + 0.25 * q, *root[1:])


guardian("Star Eater", star_eater(), P_EATER, paint_eater, clipset(
    "StarEaterClips", (fr(77), se_swim), (fr(43), se_chase), (fr(101), se_idle), (5.0, se_sleep), (fr(49), se_attack), (2.0, se_wake), 0.97), 48,
    [*wrap("Skull", 0, 4, 7, 7, 8, 3, white=(255, 214, 60), pupil=(40, 6, 60), shine=(255, 255, 255), ring=(30, 14, 84)),
     Eye("Skull", 11, 4, 5, 5, "front", white=(255, 214, 60), pupil=(40, 6, 60), pupil_at=(3, 2), ring=(30, 14, 84)),
     Eye("Skull", 11, 5, 5, 5, "side", white=(255, 214, 60), pupil=(40, 6, 60), pupil_at=(0, 1), ring=(30, 14, 84)),
     *wrap("Snout", 0, 2, 5, 4, 6, 1, white=(110, 240, 255), pupil=(40, 6, 60), ring=(30, 14, 84))], EDGE)


# ================================================================ checks and previews
def glassy(m):
    """previews only: see-through boxes (the exported file keeps its one skin)"""
    for b in m.boxes:
        o = bpy.data.objects.get(f"{m.template}__{b.name}") if b.glass else None
        if o:
            mat = bpy.data.materials.new(f"Glass_{m.template}_{b.name}")
            mat.diffuse_color = tuple(lin(v) for v in b.glass[:3]) + (1 - b.glass[3],)
            o.data.materials.clear()
            o.data.materials.append(mat)


_setup, _show = boxlib.setup_render, boxlib.show_only


def setup_render():
    for m in MOBS:
        glassy(m)
    cam = _setup()
    bpy.context.scene.display.shading.show_backface_culling = True  # as in the game: one layer of glass, not two
    return cam


def show_only(built, template):
    """each guardian in front of the water of its own zone"""
    bpy.context.scene.world.color = tuple(lin(v) for v in WATER[template])
    _show(built, template)


if __name__ == "__main__":
    boxlib.setup_render, boxlib.show_only = setup_render, show_only
    run("LostStars", MOBS, "mobs_lost_d.py")
