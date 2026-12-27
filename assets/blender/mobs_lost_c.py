# The Lost Sea, family LostStorm: the guardians of Thunder Reef and Dragon's Deep as box-mobs (see boxlib.py).
# Thunder Reef: Thunder Shark, Storm Eel, Tempest Ray, Volt Jelly, Cyclone Seahorse.
# Dragon's Deep: Drake Eel, Magma Turtle, Dragon Crab, Treasure Mimic, Sea Drake and the boss Elder Sea Dragon.
# Eleven body plans, eleven clip sets. Tricks used here:
#   - neon shapes sit on a slightly bigger dark "Rim" of the same shape, so they read as outlined cartoon bolts
#   - fire that only shows in an attack hides inside the body, pointing the other way, and flips out at its joint
#   - things that spin are four-fold symmetric and turn -45..45 degrees over and over (Euler angles can't go round)
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxlib
from boxlib import *  # noqa: F401,F403
from mobs_deep import needles, separate, tooth_paint, trim  # noqa: E402
from mobs_shells import h2, edges, wings, wing_paint, line, both, edge_light, cobble, along, depth  # noqa: E402


# ================================================================ shape helpers
def inside(x, y, p):
    hit, k = False, len(p) - 1
    for n in range(len(p)):
        (x0, y0), (x1, y1) = p[n], p[k]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            hit = not hit
        k = n
    return hit


def poly(w, h, *shapes):
    """a pixel mask from polygons in pixel units; later shapes paint over earlier ones. A shape is a list of
    points, or (letter, points); letter "." cuts a hole"""
    g = [["."] * w for _ in range(h)]
    for sh in shapes:
        ch, pts = sh if isinstance(sh[0], str) else ("#", sh)
        for j in range(h):
            for i in range(w):
                if inside(i + 0.5, j + 0.5, pts):
                    g[j][i] = ch
    return trim(["".join(r) for r in g])


def art(text):
    """a mask drawn by hand (rows padded to one width)"""
    rows = [r.strip() for r in text.strip().split("\n")]
    w = max(len(r) for r in rows)
    return [r.ljust(w, ".") for r in rows]


def updown(mask):
    return mask[::-1]


def grow(mask):
    """the same shape one pixel fatter all round (for a dark rim behind a neon shape)"""
    w, h = len(mask[0]) + 2, len(mask) + 2
    on = lambda i, j: 0 <= i - 1 < w - 2 and 0 <= j - 1 < h - 2 and mask[j - 1][i - 1] != "."
    return ["".join("#" if any(on(i + a, j + b) for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))) else "." for i in range(w)) for j in range(h)]


def outline(mask, ch, sides="lrtb"):
    """edge pixels get another letter"""
    w, h = len(mask[0]), len(mask)
    off = lambda i, j: not (0 <= i < w and 0 <= j < h) or mask[j][i] == "."
    step = {"l": (-1, 0), "r": (1, 0), "t": (0, -1), "b": (0, 1)}
    return ["".join(ch if mask[j][i] == "#" and any(off(i + step[q][0], j + step[q][1]) for q in sides) else mask[j][i] for i in range(w)) for j in range(h)]


BOLT = [(0.55, 0), (0.95, 0), (0.62, 0.40), (1.0, 0.40), (0.18, 1.0), (0.42, 0.56), (0.0, 0.56)]


def bolt(w, h, x=0, y=0):
    """a lightning bolt, its point at the bottom left"""
    return [(x + a * w, y + b * h) for a, b in BOLT]


def zigzag(n, w, amp, thick, taper=0.0):
    """a jagged spark running along the columns: n kinks over w pixels"""
    h = amp + thick
    top, low = [], []
    for k in range(n + 1):
        q = 1 - taper * k / n
        x, y = w * k / n, h / 2 + (amp / 2 if k % 2 else -amp / 2) * (0.35 if k in (0, n) else 1) * q
        top.append((x, y - thick / 2 * q))
        low.append((x, y + thick / 2 * q))
    return poly(w, math.ceil(h), top + low[::-1])


def pinned(mask, plane, px, p):
    """the box centre that puts pixel corner px = (column, row) of the mask on the point p"""
    a, b = (len(mask[0]) / 2 - px[0]) / PX, (len(mask) / 2 - px[1]) / PX
    if plane == "side":
        return (p[0], p[1] - b, p[2] + a)
    return (p[0] + a, p[1], p[2] + b) if plane == "top" else (p[0] + a, p[1] - b, p[2])


def fin(name, p, mask, px, parent, plane="side", thick=0.5, **kw):
    """a cut-out that hinges at the point p, which is where its pixel px sits"""
    return Box(name, p, pinned(mask, plane, px, p), parent=parent, mask=mask, plane=plane, thick=thick, **kw)


def fins(name, p, mask, px, parent, plane="side", thick=0.5, **kw):
    """the same for a left / right pair (give the +X one)"""
    return pair(name, p, pinned(mask, plane, px, p), mask=mask, parent=parent, plane=plane, thick=thick, **kw)


def cube(name, joint, at, size, parent=None, **kw):
    return Box(name, joint, at, size, parent, **kw)


# ================================================================ paint helpers
WHITE = (255, 255, 255)
IVORY = (255, 248, 228)


def hide(c, P, lo=0.66, hi=0.14, seam=True):
    """dark back, main colour, pale belly with a stepped seam"""
    back, top, belly = P["back"], P["top"], P["belly"]
    if c.face == "top":
        c.fill(back)
        for j in range(c.h):
            for i in (0, -1):
                c.put(i, j, mix(back, top, 0.55) if j % 3 else top)
        return
    if c.face == "bottom":
        return c.fill(belly)
    a, b = max(1, round(c.h * hi)), round(c.h * lo)
    for j in range(c.h):
        c.row(j, back if j < a else top if j < b else belly)
    if not seam:
        return
    for i in range(c.w):
        if i % 4 < 2 and a < c.h:
            c.put(i, a, mix(back, top, 0.35))
        if (i // 2) % 2 and b < c.h:
            c.put(i, b, top)


def metal(c, col, hi, lo, rivet=None):
    """polished plate: lit upper edge, dark lower edge, a slanting shine"""
    c.fill(col)
    if c.h >= 3:
        c.row(0, hi)
        c.row(-1, lo)
    if c.w >= 5 and c.h >= 4:
        for j in range(1, c.h - 1):
            i = c.w // 3 + (c.h - j) // 2
            if i < c.w - 1:
                c.put(i, j, mix(col, hi, 0.75))
    if rivet and c.w >= 6:
        for i in range(1, c.w - 1, 4):
            c.put(i, 1, rivet)


def scales(c, col, hi, lo, w=4, h=3):
    """overlapping scales: a dark lower rim and one glint each, every other row shifted"""
    for j in range(c.h):
        for i in range(c.w):
            x, y = (i + (j // h % 2) * (w // 2)) % w, j % h
            c.put(i, j, lo if y == h - 1 and 0 < x < w - 1 or y == h - 2 and x == 0 else hi if y == 0 and x == w // 2 else col)


# ================================================================ a lighter mesh for the cut-outs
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
        for loop, (x, y) in zip(bm.faces.new(vs).loops, uvs):
            loop[uvl].uv = (x / side, 1 - y / side)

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
    fa, fb = b.mask_faces()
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


def gradient(c, stops, vertical=True, bright=False, rev=False):
    """stepped colours from the top (or front) to the far side, with a checkered seam"""
    n = c.h if vertical else c.w
    for j in range(c.h):
        for i in range(c.w):
            k = (j if vertical else i) + ((i + j) % 2) * 0.8
            q = min(len(stops) - 1, int(k / max(1, n) * len(stops)))
            c.put(i, j, stops[len(stops) - 1 - q if rev else q], bright)


def lit(c, col):
    c.fill(col)
    c.bright = {(i, j) for i in range(c.w) for j in range(c.h)}


def fangs(c, P):
    """a tooth strip: gum along the root, ivory teeth"""
    lit(c, P.get("tooth", IVORY))


def outer(c, box):
    """painting the outward face of a left / right pair?"""
    return c.face == ("left" if box.endswith("L") else "right")


def stripes_of(P, *names):
    return [P[n] for n in names]


# ================================================================ THUNDER SHARK
def bolt_up(w, h, x=0, y=0):
    """a bolt that stands on its wide end and leans back: a fin"""
    return [(x + (1 - a) * w, y + (1 - b) * h) for a, b in BOLT]


def bolt_down(w, h, x=0, y=0):
    return [(x + (1 - a) * w, y + b * h) for a, b in BOLT]


def bolt_out(w, h):
    """a bolt that shoots out sideways and sweeps back (seen from above, column 0 = the body)"""
    return [(b * w, (1 - a) * h) for a, b in BOLT]


TS_DORSAL = poly(14, 25, bolt_up(14, 25))
TS_TAIL = poly(17, 36, bolt_up(16, 22, 1, 0), bolt_down(12, 16, 1, 19), [(0, 17), (6, 17), (6, 24), (0, 24)])
TS_PEC = poly(23, 13, bolt_out(23, 13))
TS_SMALL = poly(8, 9, bolt_up(8, 9))
TS_FLANK = zigzag(5, 21, 5, 2.2)
TS_FLANK2 = zigzag(3, 13, 3, 2, 0.5)
TS_TOP = needles(16, {1: 4, 4: 3, 7: 4, 10: 3, 13: 5}, 6, up=False)
TS_LOW = needles(15, {1: 5, 4: 3, 7: 4, 10: 3, 12: 2}, 6)
TS_TOPF = needles(12, {0: 3, 3: 4, 8: 4, 11: 3}, 5, up=False)
TS_LOWF = needles(12, {1: 3, 4: 2, 7: 2, 10: 3}, 4)


def thunder_shark():
    volt, spark = (255, 214, 30), (70, 170, 255)
    b = [
        cube("Body", (0, 5.4, 0.5), (0, 5.4, 0.5), (5.33, 5.33, 7.33)),
        cube("Hump", (0, 7.8, 0.5), (0, 8.3, 0.4), (3.33, 1.0, 6.0), "Body"),
        cube("Head", (0, 5.6, -2.8), (0, 6.3, -5.1), (6.0, 3.33, 5.0), "Body"),
        cube("Snout", (0, 6.0, -7.4), (0, 5.95, -8.8), (4.0, 2.33, 2.67), "Head"),
        cube("Nose", (0, 6.0, -10.0), (0, 6.2, -10.5), (3.0, 1.33, 1.0), "Snout"),
        cube("Jaw", (0, 4.4, -2.9), (0, 3.6, -5.9), (4.67, 1.33, 6.67), "Body"),
        cube("Rump", (0, 5.5, 3.8), (0, 5.6, 5.9), (4.0, 4.0, 4.67), "Body"),
        cube("Stem", (0, 5.7, 8.0), (0, 5.7, 9.7), (2.33, 2.33, 3.67), "Rump"),
    ]
    b += pair("TeethTop", (1.85, 4.8, -7.3), (1.85, 4.35, -7.2), parent="Head", mask=TS_TOP, thick=0.33)
    b += [fin("TeethTopF", (0, 4.85, -9.9), TS_TOPF, (6, 0), "Head", "front", 0.33)]
    b += pair("TeethLow", (2.05, 4.1, -6.6), (2.05, 4.9, -6.7), parent="Jaw", mask=TS_LOW, thick=0.33)
    b += [fin("TeethLowF", (0, 4.2, -9.0), TS_LOWF, (6, 4), "Jaw", "front", 0.33)]
    b += [
        fin("DorsalRim", (0, 8.4, 0.4), grow(TS_DORSAL), (5, 25), "Hump", thick=0.6),
        fin("Dorsal", (0, 8.4, 0.4), TS_DORSAL, (4, 24), "DorsalRim", thick=0.95, glow=volt, light=16),
        fin("TailRim", (0, 5.8, 11.2), grow(TS_TAIL), (2, 21), "Stem", thick=0.6),
        fin("Tail", (0, 5.8, 11.2), TS_TAIL, (1, 20), "TailRim", thick=0.95, glow=volt, light=14),
        fin("Dorsal2", (0, 7.4, 5.6), TS_SMALL, (2, 9), "Rump", thick=0.7, glow=spark),
        fin("Anal", (0, 3.8, 5.6), updown(TS_SMALL), (2, 0), "Rump", thick=0.7, glow=spark),
        cube("FlankA", (0, 5.6, 0.5), (0, 5.6, 0.5), None, "Body", mask=TS_FLANK, thick=5.6, glow=volt),
        cube("FlankB", (0, 5.7, 5.9), (0, 5.7, 5.9), None, "Rump", mask=TS_FLANK2, thick=4.25, glow=volt),
    ]
    b += fins("PecRim", (2.4, 4.1, -0.8), grow(TS_PEC), (2, 4), "Body", "top", 0.5)
    b += [Box("Pec" + sd, (sg * 2.4, 4.1, -0.8), pinned(m, "top", px, (sg * 2.4, 4.1, -0.8)), parent="PecRim" + sd, mask=m, plane="top", thick=0.85, glow=volt)
          for sd, sg, m, px in (("L", -1, flip(TS_PEC), (len(TS_PEC[0]) - 1, 3)), ("R", 1, TS_PEC, (1, 3)))]
    return b


def thunder_shark_paint(c, box, P):
    top, back, belly, hi = P["top"], P["back"], P["belly"], P["hi"]
    if box.startswith("Teeth"):
        return tooth_paint(c, P, "Low" in box)
    if "Rim" in box:
        c.fill(back)
        return edge_light(c, P["_b"][box], hi, None)
    if box in ("Body", "Rump", "Stem"):
        hide(c, P, 0.68, 0.1)
        if box == "Body" and c.side:
            for g in range(4):  # charged gills
                c.rect(1 + g * 2, 4, 1, 7 - g % 2, P["ink"])
        if box == "Body" and c.face == "front":
            c.rect(1, 6, c.w - 2, c.h - 6, P["throat"])
    elif box == "Hump":
        c.fill(back)
        if c.side:
            c.row(-1, top)
    elif box in ("Head", "Snout", "Nose"):
        hide(c, P, 0.8 if box != "Nose" else 0.99, 0.12, box != "Nose")
        if c.face == "bottom":
            c.fill(P["mouth"])
            c.stripes(mul(P["mouth"], 0.8), 3, 1, start=1, vertical=False)
        elif box == "Head" and c.side:  # the brow comes down hard towards the nose
            c.rect(0, 1, 5, 1, P["ink"])
            c.rect(4, 0, 4, 1, P["ink"])
            c.rect(0, 0, 4, 1, hi)
            for k, (i, j) in enumerate(((6, 5), (8, 6), (10, 5), (12, 6))):
                c.put(i, j, P["spark"], True)
        elif box == "Head" and c.face == "front":
            c.rect(0, 1, 4, 1, P["ink"])
            c.rect(c.w - 4, 1, 4, 1, P["ink"])
            c.rect(4, 0, 2, 2, back)
            c.rect(c.w - 6, 0, 2, 2, back)
        elif box == "Snout" and c.face != "top":
            c.row(0, hi)
            if c.side:
                for i, j in ((2, 2), (5, 3)):
                    c.put(i, j, P["spark"], True)
        elif box == "Nose" and c.face == "front":
            c.rect(1, 2, 2, 1, P["ink"])
            c.rect(c.w - 3, 2, 2, 1, P["ink"])
        elif c.face == "top":
            c.rect(c.w // 2 - 1, 0, c.w - 2 * (c.w // 2 - 1), c.h, top)
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 2, 3, 4, c.h - 6, P["tongue"])
        elif c.face not in ("bottom", "back"):
            c.row(0, P["gum"])


P_SHARK = dict(top=(66, 98, 214), back=(44, 62, 158), belly=(222, 232, 255), hi=(118, 152, 250), ink=(16, 20, 56), spark=(110, 200, 255),
               mouth=(214, 44, 84), throat=(96, 14, 50), tongue=(255, 130, 150), gum=(130, 30, 70), tooth=IVORY, lid=(44, 62, 158))


# ================================================================ STORM EEL
def disc(d, hole=0.0):
    r = d / 2
    return ["".join("#" if hole <= math.hypot(i + 0.5 - r, j + 0.5 - r) <= r + 0.12 else "." for i in range(d)) for j in range(d)]


SE_TAIL = poly(13, 17, [(0, 6), (5, 3), (12, 0), (13, 1), (8, 6), (9, 8.5), (8, 11), (13, 16), (12, 17), (5, 14), (0, 11)])
SE_PEC = poly(11, 9, [(0, 0), (6, 1), (11, 6), (8, 6), (9, 9), (5, 7), (4, 9), (0, 5)])
SE_ARC = zigzag(4, 14, 4, 1.4)
SE_TOP = needles(12, {0: 4, 3: 2, 5: 3, 8: 2, 11: 4}, 5, up=False)
SE_LOW = needles(12, {1: 3, 4: 2, 7: 2, 10: 3}, 4)
COILS = (("A", "Body", 6.45, -0.6, 1.0), ("B", "S2", 6.2, 3.4, 1.0), ("C", "S3", 5.9, 7.4, 0.8))


def storm_eel():
    ball = (60, 190, 255)
    b = [
        cube("Body", (0, 4.4, -0.8), (0, 4.4, -0.8), (3.67, 4.0, 4.67)),
        cube("Collar", (0, 4.4, -3.0), (0, 4.5, -3.3), (4.33, 4.67, 1.0), "Body"),
        cube("Head", (0, 4.6, -3.4), (0, 5.4, -6.1), (4.67, 3.0, 5.0), "Body"),
        cube("Snout", (0, 5.0, -8.4), (0, 5.05, -9.2), (3.67, 2.0, 1.67), "Head"),
        cube("Jaw", (0, 3.8, -3.6), (0, 3.15, -6.8), (4.33, 1.33, 6.0), "Head"),
        cube("Goggles", (0, 6.0, -7.0), (0, 5.9, -7.1), (6.0, 2.33, 2.67), "Head"),
        cube("S2", (0, 4.4, 1.3), (0, 4.4, 3.4), (3.33, 3.67, 4.67), "Body"),
        cube("S3", (0, 4.4, 5.4), (0, 4.4, 7.4), (3.0, 3.33, 4.33), "S2"),
        cube("S4", (0, 4.4, 9.3), (0, 4.4, 11.0), (2.33, 2.67, 3.67), "S3"),
        cube("S5", (0, 4.4, 12.6), (0, 4.4, 14.0), (1.67, 2.0, 3.0), "S4"),
        fin("Tail", (0, 4.4, 15.2), SE_TAIL, (1, 8.5), "S5", thick=0.5),
        fin("TailTip", (0, 4.4, 15.2), poly(9, 7, [(0, 2), (5, 2), (5, 0), (9, 3.5), (5, 7), (5, 5), (0, 5)]), (-6, 3.5), "Tail", thick=0.8, glow=ball),
        fin("TeethTop", (0, 4.2, -9.8), SE_TOP, (6, 0), "Head", "front", 0.33),
        fin("TeethLow", (0, 3.7, -9.4), SE_LOW, (6, 4), "Jaw", "front", 0.33),
    ]
    for n, parent, y, z, k in COILS:
        big_ = k == 1.0
        w = 2.0 * k
        b += [
            cube("Coil" + n, (0, y, z), (0, y + 1.7 * k, z), (1.33 * k + 0.2, 3.4 * k, 1.33 * k + 0.2), parent),
            cube("Base" + n, (0, y, z), (0, y + 0.2, z), (w + 0.67, 0.8, w + 0.67), "Coil" + n),
            fin("Ring" + n, (0, y + 3.4 * k, z), disc(9 if big_ else 7), (4.5 if big_ else 3.5,) * 2, "Coil" + n, "top", 0.9),
            cube("Ball" + n, (0, y + 3.7 * k, z), (0, y + 4.3 * k + 0.1, z), (1.4 * k,) * 3, "Coil" + n, glow=ball, light=14 if n == "B" else 0),
        ]
    b += [
        fin("ArcA", (0, 10.75, -0.6), SE_ARC, (0, 2.5), "BallA", thick=0.33, glow=(150, 210, 255)),
        fin("ArcB", (0, 10.5, 3.4), SE_ARC, (0, 2.5), "BallB", thick=0.33, glow=(150, 210, 255)),
    ]
    b += fins("Pec", (1.7, 3.6, -1.6), SE_PEC, (0, 2), "Body", "top", 0.4)
    return b


def storm_eel_paint(c, box, P):
    top, back, belly, hi = P["top"], P["back"], P["belly"], P["hi"]
    brass, bhi, blo = P["brass"], P["brass_hi"], P["brass_lo"]
    if box.startswith("Teeth"):
        tooth_paint(c, P, "Low" in box)
        if box == "TeethTop":  # one gold tooth
            for j in range(1, c.h):
                c.put(-1, j, bhi, True)
        return
    if box in ("Body", "S2", "S3", "S4", "S5"):
        hide(c, P, 0.7, 0.12)
        if c.side:
            for i in range(1, c.w, 4):  # portholes of light along the flank
                c.rect(i, c.h // 2 - 1, 2, 2, P["spark"], True)
                c.put(i, c.h // 2 - 1, WHITE, True)
            j = round(c.h * 0.7)
            for i in range(0, c.w, 3):
                c.rect(i, j + 1, 1, c.h, mul(belly, 0.86))
        if box != "Body" and c.face in ("left", "right", "top", "bottom"):  # brass hoop where the segments meet
            along(c, 0, bhi if c.face == "top" else brass)
            along(c, 1, blo)
    elif box == "Collar" or box.startswith("Base"):
        metal(c, brass, bhi, blo, P["rivet"])
    elif box.startswith("Coil"):  # copper windings
        for j in range(c.h):
            c.row(j, P["copper"] if j % 2 else P["copper_lo"])
        c.col(c.w // 2, mix(P["copper"], bhi, 0.5))
        for j in range(1, c.h, 2):
            c.put(0, j, mix(P["copper"], WHITE, 0.25))
    elif box.startswith("Ring"):
        c.fill(brass)
        edge_light(c, P["_b"][box], bhi, blo)
        c.rect(c.w // 2 - 1, c.h // 2 - 1, 3, 3, blo)
        c.rect(2, 2, 2, 1, WHITE)
    elif box in ("Head", "Snout"):
        hide(c, P, 0.85, 0.12)
        if c.face == "bottom":
            c.fill(P["mouth"])
        elif c.face != "top":
            c.row(-1, P["gum"])
            if box == "Snout" and c.face == "front":
                c.rect(1, 1, 2, 1, P["ink"])
                c.rect(c.w - 3, 1, 2, 1, P["ink"])
            if box == "Head" and c.side:  # goggle strap
                c.rect(4, 1, c.w - 4, 2, P["strap"])
                c.rect(9, 1, 2, 2, brass)
        else:
            c.rect(c.w // 2 - 1, 0, 2, c.h, top)
    elif box == "Goggles":
        metal(c, brass, bhi, blo)
        if c.side or c.face == "front":
            c.border(blo)
            c.row(0, bhi)
        if c.face == "top":
            c.fill(P["strap"])
            c.rect(0, 0, 3, c.h, brass)
            c.rect(c.w - 3, 0, 3, c.h, brass)
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 2, 3, 4, c.h - 7, P["tongue"])
        elif c.face not in ("bottom", "back"):
            c.row(0, P["gum"])
            c.row(-1, mul(belly, 0.85))
    elif box == "Tail" or box.startswith("Pec"):
        c.fill(top)
        for i in range(c.w):
            for j in range(c.h):
                if (j if box == "Tail" else i + j) % 3 == 0:
                    c.put(i, j, back)
        edge_light(c, P["_b"][box], hi, None)


P_STORMEEL = dict(top=(142, 78, 206), back=(82, 42, 138), belly=(244, 214, 255), hi=(196, 140, 250), ink=(38, 16, 66), spark=(90, 220, 255),
                  brass=(214, 150, 52), brass_hi=(255, 214, 112), brass_lo=(140, 84, 34), rivet=(255, 240, 180), copper=(226, 116, 62), copper_lo=(140, 56, 40), strap=(74, 44, 52),
                  mouth=(200, 40, 110), tongue=(255, 140, 180), gum=(120, 24, 84), tooth=IVORY, lid=(140, 84, 34))


# ================================================================ TEMPEST RAY
_n = 29
TR_WING = edges([round(0.016 * u * u + 0.18 * u) for u in range(_n)],
                [round(27 - 0.34 * u + 3.2 * abs(math.sin((u + 1.5) * math.pi / 7.5)) - (u > 25) * (u - 25) * 1.2) for u in range(_n)])
TR_BOLT1 = poly(17, 11, [(0, 3), (8, 1.5), (7, 5), (17, 4), (17, 7), (4.5, 9.5), (6, 5.8), (0, 7)])
TR_BOLT2 = poly(15, 11, [(0, 4), (6, 2.5), (5.5, 5.5), (15, 5), (4, 10.5), (5, 7), (0, 8)])
TR_DROP = poly(13, 14, [(9.5, 0), (13, 2.5), (7.6, 5.6), (10.4, 7.4), (0, 14), (4.6, 7.6), (2.2, 6)])


def cumulus(w, h, *bumps):
    """a cloud seen from the side: round bumps (x, y, radius) over a flat, slightly rounded base"""
    return trim(["".join("#" if any((i + 0.5 - x) ** 2 + (j + 0.5 - y) ** 2 <= r * r for x, y, r in bumps) or (j >= h - 5 and 1.5 + (j == h - 1) * 1.5 < i + 0.5 < w - 1.5 - (j == h - 1) * 1.5) else "."
                         for i in range(w)) for j in range(h)])


TR_CLOUD_S = cumulus(34, 19, (5, 13, 5), (12, 8, 6.6), (20, 6.4, 6.4), (27, 11, 5.6), (30, 14, 4))
TR_CLOUD_F = cumulus(30, 17, (5, 11.5, 5), (13, 6.6, 6.6), (21, 9, 5.8), (26, 12, 4))
TR_PUFF = cumulus(16, 11, (4, 7, 4), (9.5, 4.8, 4.8), (13, 7.6, 3))


def tempest_ray():
    volt, flash = (255, 214, 30), (90, 180, 255)
    b = [
        cube("Body", (0, 2.6, 0.5), (0, 2.6, 0.5), (6.0, 2.67, 8.33)),
        cube("Head", (0, 2.7, -3.2), (0, 2.8, -4.8), (5.33, 2.33, 3.33), "Body"),
        cube("Jaw", (0, 1.9, -3.4), (0, 1.4, -5.0), (5.0, 1.0, 3.33), "Head"),
        cube("EyeL", (-1.9, 3.6, -5.2), (-1.9, 4.2, -5.3), (1.67, 1.67, 1.67), "Head"),
        cube("EyeR", (1.9, 3.6, -5.2), (1.9, 4.2, -5.3), (1.67, 1.67, 1.67), "Head"),
        fin("Fangs", (0, 1.95, -6.7), needles(14, {0: 3, 3: 2, 10: 2, 13: 3}, 4), (7, 4), "Jaw", "front", 0.33),
        # the storm it carries: a flat dark base, two towers of cloud and puffs all round, floating over its back
        cube("Flash", (0, 4.4, 1.0), (0, 5.1, 1.0), (6.6, 1.2, 6.6), "Body", glow=flash, light=22),
        fin("Cloud1", (0, 5.6, 1.0), TR_CLOUD_S, (17, len(TR_CLOUD_S)), "Flash", "side", 4.6),
        fin("Cloud2", (0, 5.6, 1.0), TR_CLOUD_F, (15, len(TR_CLOUD_F)), "Cloud1", "front", 4.6),
        fin("PuffL", (-2.9, 6.2, 2.6), TR_PUFF, (8, 10), "Cloud1", "side", 3.4),
        fin("PuffR", (2.9, 6.2, -0.9), TR_PUFF[::1], (8, 10), "Cloud1", "side", 3.4),
        fin("PuffF", (2.0, 6.2, 3.6), TR_PUFF, (8, 10), "Cloud1", "front", 3.2),
        fin("PuffB", (-2.0, 6.2, -1.9), TR_PUFF, (8, 10), "Cloud1", "front", 3.2),
        fin("DropL", (-4.4, 7.4, 1.8), TR_DROP, (12, 1), "Cloud1", "front", 0.8, glow=volt, light=10),
        fin("DropR", (4.4, 7.0, -0.2), flip(TR_DROP), (1, 1), "Cloud1", "front", 0.8, glow=volt),
        cube("Tail1", (0, 2.7, 4.4), (0, 2.7, 5.8), (1.67, 1.33, 3.0), "Body"),
        fin("Tail2", (0, 2.7, 7.0), TR_BOLT1, (0, 5), "Tail1", thick=0.9, glow=volt, light=12),
        fin("Tail3", (0, 2.6, 12.3), TR_BOLT2, (0, 6), "Tail2", thick=0.75, glow=volt),
    ]
    b += wings(TR_WING, (0, 10, 20, 29), (1.33, 0.87, 0.5), 2.67, 2.4, -4.6)
    return b


def spiral(x, y, turns, r):
    """True on the arm of a storm spiral round (0, 0)"""
    d = math.hypot(x, y)
    return d < r and (math.atan2(y, x) / TAU * 1.0 + d * turns / r) % 1 < 0.36


def tempest_wing(P, u, v, d, up):
    if not up:
        return P["hi"] if d == 1 else P["belly"]
    if d == 1:
        return (P["volt"], True) if u > 3 else P["hi"]
    if d == 2 and u > 3:
        return P["back"]
    if spiral(u - 15, v - 15.5, 2.0, 7.2):  # a cyclone on each wing
        return (P["swirl"], True)
    if math.hypot(u - 15, v - 15.5) < 8.2:
        return P["back"]
    return P["top"] if (v + u // 3) % 6 else mix(P["top"], P["hi"], 0.45)


def cloud(c, P, b):
    """fat cartoon cloud: every bump is lit along its upper edge, the belly is dark and wet"""
    a, m, d = P["cl_hi"], P["cl"], P["cl_lo"]
    for i in range(c.w):
        top = next((j for j in range(c.h) if b.mask[j][i] != "."), 0)
        for j in range(c.h):
            k = j - top
            low = c.h - 1 - j
            c.put(i, j, P["cl_wet"] if low < 2 else d if low < 4 + (i // 3) % 2 else a if k < 2 + (i % 5 in (1, 2)) else m if k < 5 + (i // 2) % 3 else mix(m, d, 0.6))


def tempest_ray_paint(c, box, P):
    top, back, belly, hi = P["top"], P["back"], P["belly"], P["hi"]
    b = P["_b"][box]
    if box.startswith("Wing"):
        return wing_paint(c, b, lambda u, v, d: tempest_wing(P, u, v, d, c.face == "top"))
    if box == "Fangs":
        return tooth_paint(c, P, True)
    if box.startswith(("Cloud", "Puff")):
        return cloud(c, P, b)
    if box.startswith("Eye"):
        c.fill(back)
        c.row(0, P["ink"])
        return
    if box in ("Body", "Head"):
        hide(c, P, 0.7, 0.12)
        if box == "Body" and c.face == "bottom":
            for g in range(5):
                c.rect(3, 4 + g * 2, 4, 1, P["ink"])
                c.rect(c.w - 7, 4 + g * 2, 4, 1, P["ink"])
        if box == "Head":
            if c.face == "bottom":
                c.fill(P["mouth"])
            elif c.face in ("front", "left", "right"):
                c.row(-1, P["gum"])
                if c.face == "front":
                    c.rect(5, 3, 1, 1, P["ink"])
                    c.rect(c.w - 6, 3, 1, 1, P["ink"])
            else:  # the frown line between its eyes
                c.rect(c.w // 2 - 1, 1, 2, c.h, top)
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 3, 2, 6, c.h - 4, P["tongue"])
        elif c.face in ("front", "left", "right"):
            c.row(0, P["gum"])
    else:
        hide(c, P, 0.8, 0.2)
        for k in range(1, depth(c), 3):
            along(c, k, P["volt"])


P_RAY = dict(top=(44, 136, 168), back=(24, 70, 112), belly=(214, 242, 246), hi=(120, 214, 226), ink=(12, 30, 60), swirl=(176, 240, 255), volt=(255, 222, 64),
             cl_hi=(172, 178, 228), cl=(118, 120, 186), cl_lo=(76, 74, 142), cl_wet=(44, 40, 96), mouth=(196, 48, 84), tongue=(255, 140, 150), gum=(110, 28, 64), tooth=IVORY, lid=(24, 70, 112))


# ================================================================ VOLT JELLY
VJ_ARC1 = poly(15, 13, [(0, 7), (4, 4.6), (4.4, 6.6), (9, 2.2), (9, 4.6), (14, 0), (15, 1), (10.4, 6), (9.8, 4.6), (5.2, 8.4), (4.6, 6.8), (0, 9)],
               [(6, 7), (9, 9.4), (9.4, 8), (14, 12), (13.4, 13), (9.4, 10.8), (8.8, 11.6), (5.4, 8.4)])
VJ_ARC2 = poly(15, 11, [(0, 4), (3, 6.6), (4.6, 4.4), (8, 8.4), (9.4, 6), (15, 10), (14.4, 11), (9.6, 8.2), (8, 10.4), (4.8, 6.6), (3, 8.6), (0, 6)],
               [(4, 5), (7.4, 1), (8.6, 2.6), (12.4, 0), (13, 1), (8.6, 4.4), (7.6, 3), (5.4, 6)])
VJ_PLUG = ["..###..", ".#####.", "#######", "#######", ".#...#.", ".#...#.", ".#...#."]
VJ_RIBBON = poly(9, 25, [(1, 0), (8, 0), (7, 4), (9, 8), (6.4, 12), (8, 16), (5, 20), (5.6, 24), (4.4, 25), (3, 20), (4.6, 16), (2, 12), (4.4, 8), (0.6, 4)])
VJ_FRILL = ["".join("#" if j <= (0, 2, 3, 3, 2)[i % 5] else "." for i in range(26)) for j in range(4)]
VJ_BROW = ["###..............###", "#####..........#####", "..#####......#####..", "....####....####...."]


def volt_jelly():
    pink, violet, blue = (255, 50, 190), (170, 80, 255), (60, 160, 255)
    b = [
        cube("Base", (0, 9.6, 0), (0, 9.6, 0), (8.67, 3.67, 8.67)),
        cube("Rim", (0, 8.0, 0), (0, 7.9, 0), (10.0, 1.0, 10.0), "Base"),
        cube("Belt", (0, 11.3, 0), (0, 11.4, 0), (9.6, 0.67, 9.6), "Base"),
        cube("DomeLow", (0, 11.7, 0), (0, 12.2, 0), (8.4, 1.0, 8.4), "Base", glass=(150, 150, 255, 0.72)),
        cube("Dome", (0, 11.7, 0), (0, 14.7, 0), (10.0, 4.0, 10.0), "Base", glass=(150, 150, 255, 0.72)),
        cube("DomeTop", (0, 16.7, 0), (0, 17.4, 0), (8.0, 1.4, 8.0), "Dome", glass=(160, 160, 255, 0.68)),
        cube("DomeCap", (0, 18.1, 0), (0, 18.4, 0), (5.0, 0.6, 5.0), "Dome", glass=(170, 170, 255, 0.66)),
        Box("Shine", (0, 11.7, 0), (-3.4, 15.2, -5.1), parent="Dome", mask=["....##..", "...##..#", "..##..##", ".##..##.", "##..##..", "#..##...", "..##...."], plane="front", thick=0.17, glass=(255, 255, 255, 0.25)),
        Box("FrillA", (0, 7.6, 0), (0, 6.9, 0), parent="Base", mask=VJ_FRILL, plane="front", thick=8.6),
        Box("FrillB", (0, 7.6, 0), (0, 6.9, 0), parent="Base", mask=VJ_FRILL, plane="side", thick=8.6),
        cube("Stem", (0, 11.6, 0), (0, 12.6, 0), (1.33, 2.0, 1.33), "Base"),
        cube("Core", (0, 14.6, 0), (0, 14.6, 0), (2.33, 2.33, 2.33), "Base", glow=pink, light=24),
        Box("Brow", (0, 11.0, -4.5), (0, 10.95, -4.6), parent="Base", mask=VJ_BROW, plane="front", thick=0.5),
        fin("RibbonA", (0, 7.7, -1.4), VJ_RIBBON, (4.5, 0), "Base", "front", 0.4, glow=pink),
        fin("RibbonB", (0, 7.7, 1.4), flip(VJ_RIBBON), (4.5, 0), "Base", "front", 0.4, glow=violet),
    ]
    b += [
        fin("Arc1", (0, 14.6, 0), VJ_ARC1, (1, 8), "Core", "front", 0.4, glow=blue),
        fin("Arc2", (0, 14.6, 0), flip(VJ_ARC2), (len(VJ_ARC2[0]) - 1, 5), "Core", "front", 0.4, glow=violet),
        fin("Arc3", (0, 14.6, 0), VJ_ARC2, (1, 5), "Core", "side", 0.4, glow=blue),
        fin("Arc4", (0, 14.6, 0), flip(VJ_ARC1), (len(VJ_ARC1[0]) - 1, 8), "Core", "side", 0.4, glow=violet),
    ]
    for n, z in (("F", -3.2), ("B", 3.2)):
        b += pair("Cable" + n, (3.4, 7.6, z), (3.4, 5.9, z), size=(1.1, 3.7, 1.1), parent="Base")
        for sd, sg in (("L", -1), ("R", 1)):
            b += [cube("Wire" + n + sd, (sg * 3.4, 4.1, z), (sg * 3.4, 2.7, z), (0.8, 3.0, 0.8), "Cable" + n + sd),
                  fin("Plug" + n + sd, (sg * 3.4, 1.3, z), VJ_PLUG, (3.5, 0), "Wire" + n + sd, "front", 1.33)]
    return b


def volt_jelly_paint(c, box, P):
    brass, bhi, blo, ink = P["brass"], P["brass_hi"], P["brass_lo"], P["ink"]
    if box == "Base":
        c.fill(P["top"])
        if c.face in ("top", "bottom"):
            return c.fill(ink)
        c.row(0, P["back"])
        c.row(-1, P["back"])
        for i in range(0, c.w, 2):
            c.put(i, 1, P["hi"])
        if c.face == "front":  # a crackling zig-zag grin
            c.rect(6, 7, c.w - 12, 3, P["mouth"])
            c.rect(5, 6, 1, 2, P["mouth"])
            c.rect(c.w - 6, 6, 1, 2, P["mouth"])
            for i in range(5, c.w - 5):
                c.put(i, 7 + abs((i - 5) % 4 - 2) - (0 if 5 < i < c.w - 6 else 1), P["volt"], True)
        elif c.side or c.face == "back":  # meters and vents
            for i in range(5, c.w - 4, 5):
                c.rect(i, 4, 3, 4, P["back"])
                c.rect(i, 5, 3, 1, P["spark"], True)
                c.put(i + 1, 7, P["volt"], True)
    elif box in ("Rim", "Belt", "Stem"):
        metal(c, brass, bhi, blo, P["rivet"] if box == "Rim" else None)
        if c.face == "top":
            c.fill(P["back"] if box == "Belt" else brass)
            c.border(brass if box == "Belt" else bhi)
        if c.face == "bottom":
            c.fill(blo)
    elif box == "Brow":
        c.fill(ink)
        edge_light(c, P["_b"][box], P["back"], None)
    elif box.startswith("Frill"):
        for j, col in enumerate((P["back"], P["hi"], P["frill"], P["frill"])):
            c.row(j, col)
    elif box.startswith(("Cable", "Wire")):
        for j in range(c.h):
            c.row(j, P["cable"] if j % 4 < 2 else P["cable2"])
        if box.startswith("Cable") and c.face not in ("top", "bottom"):
            c.rect(0, 0, c.w, 2, brass)
    elif box.startswith("Plug"):
        c.fill(P["plug"])
        c.rect(0, 0, c.w, 1, P["plug_hi"])
        for j in range(4, c.h):
            c.row(j, bhi)
        c.rect(3, 2, 1, 1, P["volt"], True)


P_JELLY = dict(frill=(255, 140, 226), top=(112, 66, 196), back=(66, 36, 130), hi=(180, 132, 250), belly=(180, 132, 250), ink=(28, 14, 62), brass=(214, 150, 52), brass_hi=(255, 218, 120), brass_lo=(140, 84, 34),
               rivet=(255, 242, 190), volt=(255, 232, 70), spark=(90, 220, 255), mouth=(40, 8, 66), cable=(70, 60, 112), cable2=(255, 206, 50), plug=(236, 238, 250), plug_hi=WHITE, lid=(66, 36, 130))


# ================================================================ CYCLONE SEAHORSE
def pinwheel(d, arms=4, curl=0.34, bite=0.32):
    """a disc whose edge is cut into curling breakers: looks the same after every quarter turn"""
    r = d / 2
    rows = []
    for j in range(d):
        row = ""
        for i in range(d):
            x, y = i + 0.5 - r, j + 0.5 - r
            q = math.hypot(x, y) / r
            a = (math.atan2(y, x) / TAU * arms + q * curl * arms) % 1
            row += "#" if q <= 1.02 - bite * a else "."
        rows.append(row)
    return rows


CS_RINGS = ((30, 8.2), (24, 6.8), (18, 5.4), (14, 4.0), (10, 2.6), (6, 1.3))
CS_PLUME = poly(20, 21, [(2, 21), (1, 14), (4, 6), (10, 1), (16, 0), (20, 3), (20, 8), (17, 11), (14, 10), (14, 7), (16.6, 6.4), (15.4, 4), (11.4, 5), (9, 9), (10, 13), (15, 16), (13, 18), (9, 18), (10, 21)])
CS_EAR = poly(10, 11, [(0, 4), (6, 0), (10, 0), (8, 3), (10, 5), (8, 7), (9, 11), (5, 9), (0, 8)])
CS_DORSAL = poly(11, 14, [(0, 3), (5, 0), (11, 1), (9, 4), (11, 7), (8.4, 9), (9, 13), (4, 13), (0, 11)])


def cyclone_seahorse():
    b = [
        cube("Body", (0, 11.2, 0.2), (0, 11.6, 0.2), (4.67, 4.67, 4.33)),
        cube("Hips", (0, 9.4, 0.2), (0, 8.9, 0.2), (3.67, 1.67, 3.67), "Body"),
        cube("Plate", (0, 11.6, -1.9), (0, 11.9, -2.0), (4.0, 3.67, 1.0), "Body"),
        cube("Neck", (0, 13.6, 0.4), (0, 14.9, 0.2), (3.33, 3.0, 3.33), "Body"),
        cube("Head", (0, 16.2, 0.2), (0, 17.0, -0.7), (4.0, 3.33, 4.67), "Neck"),
        cube("Helm", (0, 17.8, 0.2), (0, 18.6, -0.4), (4.6, 1.67, 4.67), "Head"),
        cube("Snout", (0, 16.3, -2.8), (0, 16.3, -4.6), (1.67, 1.67, 3.67), "Head"),
        cube("Muzzle", (0, 16.3, -6.2), (0, 16.3, -6.8), (2.33, 2.33, 1.0), "Snout"),
        fin("Bolt", (0, 12.0, -2.6), poly(7, 9, bolt(7, 9)), (3.5, 4.5), "Plate", "front", 0.33, glow=(255, 214, 30), light=8),
        fin("Plume", (0, 19.0, 0.6), CS_PLUME, (5, 20), "Helm", thick=1.0),
        fin("Dorsal", (0, 12.0, 2.2), CS_DORSAL, (0, 7), "Body", thick=0.5),
    ]
    b += pair("Pauldron", (2.2, 13.2, 0.2), (2.9, 12.9, 0.1), size=(1.67, 2.33, 3.33), parent="Body")
    b += fins("Ear", (2.1, 16.8, 0.8), CS_EAR, (0, 6), "Head", thick=0.5)
    b += fins("Pec", (3.4, 11.9, 0.2), poly(12, 9, [(0, 2), (6, 0), (12, 2), (10, 4), (12, 6), (8, 7), (7, 9), (0, 6)]), (0, 4), "Body", "top", 0.4)
    for k, (d, y) in enumerate(CS_RINGS):
        b.append(Box(f"V{k + 1}", (0, 9.4, 0.2), (0, y, 0.2), parent="Hips", mask=pinwheel(d), plane="top", thick=1.2 - 0.05 * k))
    b += [Box("Spray", (0, 9.4, 0.2), (0, 7.6, 0.2), parent="Hips", mask=quarters(38, [(1, 14, 3, 3), (3, 9, 2, 2)]), plane="top", thick=0.9, glow=(90, 210, 255))]
    return b


def quarters(d, spots):
    """little squares (i, j, w, h) repeated at every quarter turn on a d x d grid"""
    g = [["."] * d for _ in range(d)]
    for i, j, w, h in spots:
        for a in range(i, i + w):
            for q in range(j, j + h):
                x, y = a, q
                for _ in range(4):
                    g[y][x] = "#"
                    x, y = d - 1 - y, x
    return ["".join(r) for r in g]


def vortex(c, P, turn):
    """four foaming arms, the same after a quarter turn"""
    r = c.w / 2
    for j in range(c.h):
        for i in range(c.w):
            x, y = i + 0.5 - r, j + 0.5 - c.h / 2
            if c.face == "bottom":
                x = -x
            q = math.hypot(x, y) / r
            a = (math.atan2(y, x) / TAU * 4 + q * 1.36 + turn) % 1
            foam = q > 0.86 or a < 0.16
            c.put(i, j, P["foam"] if foam else P["water_hi"] if a < 0.4 else P["water"] if a < 0.8 else P["water_lo"], foam)


def cyclone_seahorse_paint(c, box, P):
    skin, back, belly = P["top"], P["back"], P["belly"]
    st, shi, slo, gold = P["steel"], P["steel_hi"], P["steel_lo"], P["gold"]
    b = P["_b"][box]
    if box[0] == "V" and box[1:].isdigit():
        return vortex(c, P, int(box[1:]) * 0.3)
    if box in ("Body", "Neck", "Hips"):
        c.fill(skin)
        if c.face == "bottom":
            return c.fill(back)
        for j in range(c.h):  # bony rings round the body
            if j % 3 == 2:
                c.row(j, back)
            if j % 3 == 0 and c.face != "top":
                c.row(j, mix(skin, belly, 0.55))
        if c.face == "front":
            c.rect(3, 0, c.w - 6, c.h, belly)
            for j in range(2, c.h, 3):
                c.rect(3, j, c.w - 6, 1, mix(belly, back, 0.6))
        if box == "Hips" and c.face != "top":
            c.fill(st)
            c.row(0, gold)
            c.row(1, P["gold_lo"])
            c.stripes(slo, 3, 1, start=1, j0=2)
    elif box in ("Plate", "Helm") or box.startswith("Pauldron"):
        metal(c, st, shi, slo)
        if c.face in ("front", "left", "right", "back"):
            c.row(-1, gold)
            if box != "Plate":
                c.row(0, shi)
            if box.startswith("Pauldron"):
                c.row(c.h // 2, slo)
                c.rect(c.w // 2 - 1, 2, 2, 2, gold)
        if box == "Plate" and c.face == "front":
            c.border(gold)
        if box == "Helm" and c.face == "front":  # visor peak
            c.rect(c.w // 2 - 1, 0, c.w - 2 * (c.w // 2 - 1), c.h, gold)
        if c.face == "top" and box == "Helm":
            c.rect(c.w // 2 - 1, 0, c.w - 2 * (c.w // 2 - 1), c.h, gold)
    elif box == "Head":
        c.fill(skin)
        if c.face in ("left", "right"):
            c.row(-1, back)
            c.rect(7, 7, 3, 2, P["blush"])
            c.col(-1, back)
            for k in range(8):  # stern brow
                c.put(k, 1 - (k > 4), P["ink"])
        elif c.face == "bottom":
            c.fill(back)
    elif box in ("Snout", "Muzzle"):
        c.fill(skin)
        if box == "Snout":
            for k in range(1, depth(c), 3):
                along(c, k, back)
        elif c.face == "front":
            c.fill(mix(skin, belly, 0.6))
            c.rect(2, 2, c.w - 4, c.h - 4, P["ink"])
        else:
            c.fill(gold)
    elif box == "Plume":  # a breaking wave
        for j in range(c.h):
            for i in range(c.w):
                k = (i * 0.7 + j * 0.5) % 5
                c.put(i, j, P["water_hi"] if k < 1.2 else P["water"] if k < 3.6 else P["water_lo"])
        edge_light(c, b, None, None)
        on = lambda i, j: 0 <= j < c.h and 0 <= i < c.w and b.mask[j][i] != "."
        for j in range(c.h):
            for i in range(c.w):
                if on(i, j) and (not on(i, j - 1) or not on(i + 1, j)):
                    c.put(i, j, P["foam"], True)
    else:  # fins: spread rays
        for j in range(c.h):
            for i in range(c.w):
                c.put(i, j, P["fin"] if (j + i // 4) % 3 else P["fin_lo"])
        edge_light(c, b, P["fin_hi"], None)


P_SEAHORSE = dict(top=(250, 178, 52), back=(196, 104, 34), belly=(255, 232, 158), blush=(255, 120, 84), ink=(52, 26, 50), steel=(122, 146, 200), steel_hi=(220, 234, 255), steel_lo=(66, 82, 136),
                  gold=(255, 214, 92), gold_lo=(190, 120, 40), water=(40, 150, 236), water_hi=(110, 214, 255), water_lo=(28, 92, 196), foam=(236, 252, 255), fin=(255, 116, 84), fin_lo=(206, 66, 66), fin_hi=(255, 190, 120), lid=(196, 104, 34))


# ================================================================ DRAKE EEL
def smooth_path(pts, n=8):
    """a rounded line through the points (Catmull-Rom)"""
    p = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for k in range(1, len(p) - 2):
        for q in range(n):
            t = q / n
            out.append(tuple(0.5 * (2 * p[k][a] + (p[k + 1][a] - p[k - 1][a]) * t + (2 * p[k - 1][a] - 5 * p[k][a] + 4 * p[k + 1][a] - p[k + 2][a]) * t * t
                                    + (3 * p[k][a] - p[k - 1][a] - 3 * p[k + 1][a] + p[k + 2][a]) * t ** 3) for a in range(len(pts[0]))))
    return out + [tuple(pts[-1])]


def strokes(w, h, *lines):
    """a mask of thick curved lines: each line = [(x, y, radius), ...]"""
    dots = [d for ln in lines for d in smooth_path(ln, 10)]
    return trim(["".join("#" if any((i + 0.5 - x) ** 2 + (j + 0.5 - y) ** 2 <= r * r for x, y, r in dots) else "." for i in range(w)) for j in range(h)])


DE_HORN = strokes(20, 15, [(1, 11, 1.8), (6, 9.5, 1.6), (11, 8.6, 1.3), (15, 5, 1.1), (16, 1, 0.7)], [(8, 9, 1.1), (10, 5, 0.9), (9.4, 2, 0.6)])
DE_WHISK = strokes(24, 14, [(0.6, 3, 0.9), (5, 6, 0.8), (10, 9, 0.75), (15, 8, 0.75), (19, 5, 0.7), (23, 7, 0.6)])
DE_EAR = poly(13, 13, [(0, 7), (4, 2), (12, 0), (8, 4), (13, 6), (8, 7.6), (11, 12), (4, 11), (0, 10)])
FLAME = poly(13, 10, [(0, 10), (0.6, 6), (3, 7), (3.4, 2), (6, 5.4), (8.4, 0), (8.8, 5.6), (12, 3), (12, 10)])
FLAME2 = poly(12, 8, [(0, 8), (1, 4.6), (3, 6), (4, 1), (6.4, 4.6), (9, 0), (9, 4.6), (12, 3), (12, 8)])
DE_TAIL = poly(17, 21, [(0, 7), (5, 5), (9, 0), (9.6, 4.6), (16, 2), (12, 7.6), (17, 10.5), (12, 13.4), (16, 19), (9.6, 16.4), (9, 21), (5, 16), (0, 14)])
DE_PEC = poly(13, 9, [(0, 0), (7, 0), (13, 4), (9, 4.4), (11, 8), (6, 6), (4, 9), (0, 6)])
DE_TOP = needles(14, {0: 5, 3: 2, 5: 3, 8: 2, 11: 3}, 6, up=False)
DE_LOW = needles(9, {0: 4, 3: 2, 5: 2, 8: 4}, 5)
EMBER = ["#######", ".......", "#######", ".......", "#######", ".......", "#######", "......."]


def drake_eel():
    ember, gold = (255, 96, 20), (255, 190, 50)
    b = [
        cube("Body", (0, 3.0, 1.2), (0, 3.0, 1.0), (4.0, 4.0, 4.67)),
        cube("Neck1", (0, 3.6, -0.8), (0, 5.2, -1.6), (3.67, 4.33, 3.33), "Body"),
        cube("Neck2", (0, 6.9, -1.8), (0, 8.4, -2.2), (3.33, 4.0, 3.0), "Neck1"),
        cube("Head", (0, 9.7, -2.2), (0, 10.4, -4.0), (4.33, 2.67, 4.67), "Neck2"),
        cube("Brow", (0, 11.4, -4.6), (0, 11.5, -4.8), (5.0, 0.67, 2.67), "Head"),
        cube("Snout", (0, 10.0, -6.2), (0, 10.0, -7.8), (3.0, 1.67, 3.33), "Head"),
        cube("NoseTip", (0, 10.8, -8.6), (0, 11.0, -8.7), (2.33, 0.67, 1.33), "Snout"),
        cube("Jaw", (0, 9.1, -2.6), (0, 8.5, -5.9), (3.33, 1.0, 6.33), "Head"),
        cube("Ember", (0, 9.2, -3.0), (0, 9.05, -4.4), (2.4, 0.6, 3.4), "Jaw", glow=ember, light=14),
        fin("GlowA", (0, 5.2, -3.3), EMBER, (3.5, 4), "Neck1", "front", 0.6, glow=ember),
        fin("GlowB", (0, 8.2, -3.75), EMBER, (3.5, 4), "Neck2", "front", 0.6, glow=ember, light=12),
        fin("TeethLow", (0, 8.9, -8.7), DE_LOW, (4.5, 5), "Jaw", "front", 0.33),
        fin("Fire", (0, 9.6, -9.0), FIRE_JET, (0, 3.5), "Snout", thick=1.4, glow=(255, 130, 20)),
        cube("S2", (0, 3.0, 3.2), (0, 3.0, 5.0), (3.67, 3.67, 4.33), "Body"),
        cube("S3", (0, 3.0, 6.9), (0, 3.0, 8.5), (3.33, 3.33, 4.0), "S2"),
        cube("S4", (0, 3.0, 10.3), (0, 3.0, 11.8), (2.67, 2.67, 3.67), "S3"),
        cube("S5", (0, 3.0, 13.4), (0, 3.0, 14.7), (2.0, 2.0, 3.33), "S4"),
        fin("Tail", (0, 3.0, 16.1), DE_TAIL, (1, 10.5), "S5", thick=0.6),
        fin("ManeA", (0, 8.6, -0.9), rot(FLAME), (0, 6), "Neck2", thick=0.6),
        fin("ManeB", (0, 5.4, -0.1), rot(FLAME), (0, 6), "Neck1", thick=0.6),
        fin("FlameA", (0, 4.8, 1.8), FLAME2, (6, 7), "Body", thick=0.6),
        fin("FlameB", (0, 4.7, 5.0), FLAME, (6, 9), "S2", thick=0.6),
        fin("FlameC", (0, 4.5, 8.5), FLAME2, (6, 7), "S3", thick=0.6),
    ]
    b += fins("Horn", (1.5, 11.6, -3.0), DE_HORN, (1, 10), "Head", thick=0.8)
    b += fins("Whisk", (1.5, 9.8, -8.6), DE_WHISK, (0, 2), "Snout", thick=0.33)
    b += fins("Ear", (2.1, 10.2, -2.6), DE_EAR, (0, 7), "Head", thick=0.4)
    b += pair("TeethTop", (1.35, 9.4, -7.0), (1.4, 8.75, -7.2), parent="Snout", mask=DE_TOP, thick=0.33)
    b += fins("Pec", (1.9, 2.6, 0.2), DE_PEC, (0, 3), "Body", "top", 0.5)
    return b


def _jet():
    """a tongue of fire: rests inside the head pointing back, flips out of the mouth in an attack"""
    return poly(21, 7, [(0, 2.4), (6, 1.6), (9, 0.6), (13, 1.2), (16, 0), (21, 1.4), (17.6, 2.8), (21, 3.8), (17, 4.6), (20, 6.6), (14, 6), (9, 6.6), (5, 5.2), (0, 4.4)])


FIRE_JET = _jet()


def rot(mask):
    """a quarter turn: what stood up now points back (+Z)"""
    return ["".join(mask[len(mask) - 1 - x][y] for x in range(len(mask))) for y in range(len(mask[0]))]


def flames(c, b, P, axis=None):
    """fire-coloured fin: hot at the root, dark red tips (the distance from the root row / column)"""
    cols = (P["f1"], P["f2"], P["f3"], P["f4"])
    n = c.w if axis == "x" else c.h
    for j in range(c.h):
        for i in range(c.w):
            k = i if axis == "x" else c.h - 1 - j if axis != "down" else j
            q = min(3, int((k + ((i + j) % 2) * 0.7) / n * 4))
            c.put(i, j, cols[q], q == 0)


def drake_eel_paint(c, box, P):
    top, back, belly, hi = P["top"], P["back"], P["belly"], P["hi"]
    b = P["_b"][box]
    if box.startswith("Teeth"):
        return tooth_paint(c, P, "Low" in box)
    if box in ("Body", "S2", "S3", "S4", "S5", "Neck1", "Neck2"):
        neck = box.startswith("Neck")
        if c.face == "bottom" and not neck:
            c.fill(belly)
            return c.stripes(P["plate"], 3, 1, vertical=False)
        if c.face == "top" and not neck:
            scales(c, back, mix(back, top, 0.6), mix(back, P["ink"], 0.6))
            return
        scales(c, top, mix(top, hi, 0.65), mix(top, back, 0.6))
        if c.side and not neck:
            k = round(c.h * 0.7)
            c.rect(0, 0, c.w, 1, back)
            c.rect(0, k, c.w, c.h - k, belly)
            for i in range(0, c.w, 3):
                c.rect(i, k, 1, c.h - k, P["plate"])
        if neck and c.side:  # pale throat runs up the front edge
            c.rect(0, 0, 2, c.h, belly)
            for j in range(1, c.h, 2):
                c.rect(0, j, 2, 1, P["plate"])
        if neck and c.face == "front":
            c.fill(P["ink"])
            c.col(0, belly)
            c.col(-1, belly)
    elif box in ("Head", "Snout"):
        scales(c, top, mix(top, hi, 0.65), mix(top, back, 0.6))
        if c.face == "bottom":
            c.fill(P["mouth"])
            c.stripes(mul(P["mouth"], 0.75), 3, 1, start=1, vertical=False)
        elif c.face == "top":
            scales(c, back, mix(back, top, 0.6), mix(back, P["ink"], 0.6))
        elif c.face != "back":
            c.row(-1, P["gum"])
            if box == "Snout" and c.side:
                c.fill(top)
                c.row(0, hi)
                c.row(-1, P["gum"])
            if box == "Snout" and c.face == "front":
                c.fill(top)
                c.row(-1, P["gum"])
                c.rect(1, 1, 2, 2, P["ink"])
                c.rect(c.w - 3, 1, 2, 2, P["ink"])
                c.put(2, 2, P["f1"], True)
                c.put(-3, 2, P["f1"], True)
    elif box in ("Brow", "NoseTip"):
        c.fill(back)
        if c.face != "bottom":
            c.row(0, P["gold"]) if c.face != "top" else c.border(P["gold"])
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
        elif c.face not in ("bottom", "back"):
            c.row(0, P["gum"])
            for i in range(2, c.w, 3):
                c.put(i, 2, P["plate"])
        elif c.face == "bottom":
            c.stripes(P["plate"], 3, 1, vertical=False)
    elif box.startswith(("Flame", "Pec")):
        flames(c, b, P)
        if box.startswith("Pec"):
            for i in range(c.w):
                k = i if box.endswith("R") else c.w - 1 - i
                c.col(i, (P["f1"], P["f2"], P["f3"], P["f4"])[min(3, k * 4 // c.w)])
    elif box.startswith(("Mane", "Tail", "Ear")):
        flames(c, b, P, "x")
    elif box.startswith("Horn"):
        for i in range(c.w):
            c.col(i, mix(P["gold_lo"], P["gold"], i / 6) if i < 6 else mix(P["gold"], IVORY, min(1, (i - 6) / (c.w - 7))))
        for i in range(2, 12, 3):
            c.col(i, P["gold_lo"])
    elif box.startswith("Whisk"):
        for i in range(c.w):
            c.col(i, P["gold"] if i < c.w - 5 else P["f1"])


FIRE = dict(f1=(255, 226, 96), f2=(255, 162, 40), f3=(244, 88, 28), f4=(170, 34, 40))
P_DRAKEEEL = dict(FIRE, top=(222, 62, 40), back=(138, 26, 44), belly=(255, 222, 160), plate=(238, 168, 92), hi=(255, 122, 66), ink=(58, 14, 32), gold=(255, 200, 70), gold_lo=(168, 98, 34),
                  mouth=(130, 20, 40), gum=(104, 16, 40), tooth=IVORY, lid=(138, 26, 44))


# ================================================================ MAGMA TURTLE
TIERS = ((13.33, 2.67, 15.33, 6.6), (10.0, 2.33, 11.67, 9.1), (6.67, 2.33, 8.0, 11.4), (5.0, 1.33, 6.0, 13.2))  # width, height, depth, middle


def lava_stair(depths):
    """the outline of the volcano, one pixel fatter: a slab of it shows as lava streams down two opposite sides"""
    W = round(max(depths) * PX) + 2
    rows = []
    for (w, h, d, y), full in reversed(list(zip(TIERS, depths))):
        rows += [("#" * (round(full * PX) + 2)).center(W, ".")] * round(h * PX)
    return rows


def lava_mask(k):
    rows = lava_stair([t[k] for t in TIERS])
    W = len(rows[0])
    out = []
    for j, r in enumerate(rows):  # hollow, but every step of the volcano is covered up to the wall above it
        n = r.count("#")
        above = rows[j - 1].count("#") if j else 0
        keep = max(3, (n - above) // 2 + 2)
        out.append("".join(ch if ch == "#" and min(i - (W - n) // 2, (W + n) // 2 - 1 - i) < keep else "." for i, ch in enumerate(r)))
    return out


MT_PLUME = strokes(17, 24, [(8.5, 23, 2.2), (8.5, 14, 2.2), (8.5, 5, 2.4), (8.5, 2, 1.2)], [(8.5, 14, 1.6), (4, 7, 1.4), (1.6, 9, 1.0)], [(8.5, 13, 1.6), (13, 5, 1.4), (15.4, 8, 1.0)])
MT_ROCK = poly(13, 9, [(0, 9), (1, 4), (3, 6), (5, 0), (8, 5), (10, 2), (13, 9)])


def magma_turtle():
    lava = (255, 92, 14)
    b = [
        cube("Body", (0, 3.6, 0), (0, 3.7, 0), (11.0, 2.67, 12.67)),
        cube("Seam", (0, 5.0, 0), (0, 5.0, 0), (12.6, 0.8, 14.6), "Body", glow=lava, light=18),
    ]
    for k, (w, h, d, y) in enumerate(TIERS):
        b.append(cube(f"Shell{k + 1}", (0, y - h / 2, 0), (0, y, 0), (w, h, d), f"Shell{k}" if k else "Body"))
    top = TIERS[-1][3] + TIERS[-1][1] / 2
    fz, fx = lava_mask(2), lava_mask(0)
    b += [
        cube("Lava", (0, top, 0), (0, top - 0.2, 0), (3.8, 1.2, 4.6), "Shell4", glow=(255, 150, 20), light=26),
        fin("StreamZ", (0.8, top + 0.2, 0), fz, (len(fz[0]) / 2, 0), "Shell1", "side", 1.67, glow=lava),
        fin("StreamX", (0, top + 0.2, -0.9), fx, (len(fx[0]) / 2, 0), "Shell1", "front", 1.67, glow=lava),
        fin("PlumeA", (0, top - 0.4, 0), updown(MT_PLUME), (8.5, 0), "Shell4", "front", 1.0, glow=(255, 130, 20)),
        fin("PlumeB", (0, top - 0.4, 0), updown(MT_PLUME), (8.5, 0), "Shell4", "side", 1.0, glow=(255, 130, 20)),
        cube("Smoke1", (0, top, 0), (0.3, 15.9, 0.4), (3.67, 2.33, 3.67), "Shell4"),
        cube("Smoke2", (0.3, 16.6, 0.4), (-0.9, 18.0, 1.2), (3.0, 2.33, 3.0), "Smoke1"),
        cube("Smoke3", (-0.9, 18.6, 1.2), (0.3, 20.0, 2.2), (2.0, 1.67, 2.0), "Smoke2"),
        cube("Neck", (0, 4.0, -6.0), (0, 4.3, -7.2), (3.67, 3.0, 3.33), "Body"),
        cube("Head", (0, 4.6, -8.2), (0, 5.4, -10.4), (5.67, 4.0, 5.0), "Neck"),
        cube("Brow", (0, 7.0, -11.0), (0, 7.4, -10.8), (6.33, 1.0, 4.67), "Head"),
        cube("Beak", (0, 5.0, -12.6), (0, 4.9, -13.4), (4.0, 2.33, 1.67), "Head"),
        cube("Jaw", (0, 3.4, -8.8), (0, 2.85, -11.4), (4.67, 1.33, 5.33), "Head"),
        cube("Tail1", (0, 3.6, 6.0), (0, 3.5, 7.4), (2.33, 2.0, 3.33), "Body"),
        cube("Tail2", (0, 3.4, 8.6), (0, 3.4, 9.9), (3.0, 2.67, 2.67), "Tail1"),
    ]
    b += pair("Rock", (5.6, 7.8, -4.4), (5.7, 9.3, -4.6), parent="Shell1", mask=MT_ROCK, thick=1.8)
    for n, z in (("F", -4.0), ("B", 4.2)):
        b += pair("Leg" + n, (4.4, 3.8, z), (5.3, 2.7, z), size=(3.67, 4.0, 4.0), parent="Body")
        for sd, sg in (("L", -1), ("R", 1)):
            b.append(cube("Foot" + n + sd, (sg * 5.6, 1.2, z), (sg * 5.6, 0.6, z - 0.4), (4.2, 1.33, 4.67), "Leg" + n + sd))
    return b


def magma_turtle_paint(c, box, P):
    top, back, belly, hi, ink = P["top"], P["back"], P["belly"], P["hi"], P["ink"]
    if box.startswith("Shell") or box.startswith("Rock"):
        cobble(c, P["stone"], P["gap"], 34, P["lava"])
        if box == "Shell4" and c.face == "top":
            c.border(P["stone"][2])
            for _ in range(5):
                c.put(c.rnd.randrange(c.w), c.rnd.randrange(c.h), P["f1"], True)
        elif c.face not in ("top", "bottom"):  # scorched lip along the top of every step
            for i in range(c.w):
                c.put(i, 0, P["stone_hi"] if i % 5 else P["gap"])
        return
    if box.startswith("Smoke"):
        k = int(box[-1])
        a, m, d = P["smoke"][k - 1]
        if c.face == "bottom":
            return c.fill(P["f3"] if k == 1 else d)
        if c.face == "top":
            c.fill(a)
            return
        for j in range(c.h):
            for i in range(c.w):
                q = (j + 0.5) / c.h + 0.12 * math.sin(i * 1.7 + k)
                c.put(i, j, a if q < 0.36 else m if q < 0.72 else (P["f3"] if k == 1 and q > 0.86 else d))
        return
    if box in ("Body", "Neck", "Head", "Tail1") or box.startswith("Leg"):
        c.fill(top)
        if c.face == "bottom":
            return c.fill(belly)
        n = max(2, c.w * c.h // 26)
        for _ in range(n):  # leathery plates
            i, j = c.rnd.randrange(c.w), c.rnd.randrange(c.h)
            c.rect(i, j, 2, 2, back)
            c.put(min(i, c.w - 1), j, mix(top, hi, 0.6))
        if box == "Body" and c.face != "top":
            c.rect(0, c.h // 2, c.w, c.h, belly)
            c.stripes(mix(belly, back, 0.5), 5, 1, j0=c.h // 2)
        if box == "Neck":
            c.stripes(back, 3, 1, start=1, vertical=c.side)
        if box == "Head" and c.face in ("left", "right", "front"):
            c.row(-1, P["gum"])
            for i, j in ((9, 8), (11, 7), (10, 9)) if c.side else ():
                c.put(i, j, back)
    elif box == "Brow":
        cobble(c, P["stone"], P["gap"], 12, P["lava"])
        if c.face in ("front", "left", "right"):
            c.row(0, P["stone_hi"])
    elif box == "Beak":
        c.fill(P["beak"])
        if c.face == "front":
            c.rect(2, 1, 2, 1, ink)
            c.rect(c.w - 4, 1, 2, 1, ink)
            for i in range(c.w):
                c.put(i, -1, IVORY if i in (0, c.w - 1, c.w // 2 - 1, c.w // 2) else P["gum"], i in (0, c.w - 1))
        elif c.side:
            c.row(0, mix(P["beak"], WHITE, 0.4))
            c.row(-1, P["beak_lo"])
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 2, 3, 4, c.h - 6, P["f2"])
        elif c.face in ("front", "left", "right"):
            c.row(0, P["gum"])
            c.row(-1, mix(belly, back, 0.5))
            if c.face == "front":
                for i in (2, c.w - 3):  # underbite
                    c.put(i, 0, IVORY, True)
                    c.put(i, 1, IVORY, True)
    elif box.startswith("Foot"):
        c.fill(back)
        if c.face == "front" or c.side:
            for i in range(1 if c.face == "front" else 0, c.w if c.face == "front" else 5, 4):
                c.rect(i, 1, 3 if c.face == "front" else 2, c.h, P["claw"])
            c.row(0, top)
    elif box == "Tail2":
        cobble(c, P["stone"], P["gap"], 12, P["lava"])


P_TURTLE = dict(FIRE, top=(104, 122, 158), back=(66, 78, 112), belly=(196, 190, 186), hi=(160, 180, 212), ink=(26, 18, 26), stone=((66, 56, 70), (54, 46, 60), (82, 70, 84)), stone_hi=(128, 110, 122), gap=(24, 16, 24), lava=(255, 128, 24),
                smoke=(((196, 176, 178), (142, 122, 130), (92, 76, 88)), ((176, 162, 172), (128, 114, 126), (86, 74, 88)), ((160, 150, 162), (118, 108, 122), (84, 76, 90))),
                beak=(232, 196, 130), beak_lo=(166, 118, 70), claw=(38, 30, 40), mouth=(120, 24, 34), gum=(74, 22, 36), lid=(66, 78, 112))


# ================================================================ DRAGON CRAB
DC_CRAN = poly(25, 24, [(0, 8), (4, 5), (9, 1), (15, 0), (21, 2), (25, 6), (24, 12), (25, 17), (20, 16), (18, 20), (14, 18), (12, 24), (6, 24), (3, 19), (0, 18)],
               (".", [(3, 9), (6, 7), (10, 8), (11, 12), (8, 14.4), (4, 13)]), (".", [(15, 9), (19, 8), (20, 12), (17, 14)]))
DC_SNOUT = poly(27, 15, [(0, 8), (1, 4), (5, 2), (9, 3), (15, 3), (20, 1), (27, 0), (27, 12), (18, 12), (12, 11), (6, 12), (2, 12)], (".", [(3, 5), (6, 4.4), (7, 6), (5, 7.4), (3, 7)]))
DC_TOP = needles(26, {1: 7, 3: 7, 7: 3, 10: 5, 13: 3, 16: 5, 19: 3, 22: 4}, 9, up=False)
DC_FRONT = art("""
...##########...
.##############.
###...####...###
###...####...###
####..####..####
################
.##.########.##.
.##..##..##..##.
.##..##..##..##.
.##..........##.
.##..........##.
.#............#.
""")
DC_HORN = strokes(27, 21, [(1.6, 18, 2.4), (8, 17, 2.2), (15, 14.4, 1.9), (21, 9, 1.4), (24.4, 2, 0.8)])
DC_HORN2 = strokes(12, 12, [(1, 9, 1.4), (5, 7, 1.2), (9, 2, 0.7)])
DC_PINCH = poly(17, 11, [(17, 1), (17, 10), (12, 11), (6, 9.6), (0, 11), (1, 6), (5, 2), (11, 0)], (".", [(5, 9), (7, 7.4), (9, 9.6)]))
DC_THUMB = poly(14, 7, [(14, 0), (14, 6), (8, 7), (2, 4), (0, 0), (4, 1.6), (7, 0), (9, 1.6), (11, 0)])


def dragon_crab():
    ember = (255, 110, 20)
    b = [
        cube("Body", (0, 3.8, 0.6), (0, 3.8, 0.4), (9.33, 3.0, 7.33)),
        cube("Face", (0, 3.8, -3.2), (0, 3.7, -3.9), (6.67, 2.67, 1.67), "Body"),
        cube("EyeL", (-3.6, 4.6, -4.0), (-3.7, 6.6, -4.5), (2.0, 3.67, 1.67), "Face"),
        cube("EyeR", (3.6, 4.6, -4.0), (3.7, 6.6, -4.5), (2.0, 3.67, 1.67), "Face"),
        # the skull it lives in
        fin("Skull", (0, 5.6, 2.6), DC_CRAN, (13, 24), "Body", thick=8.0),
        fin("Snout", (0, 9.6, -1.0), DC_SNOUT, (26, 6), "Skull", thick=5.0),
        cube("Gaze", (0, 9.6, 0.8), (0, 9.3, 0.55), (7.4, 1.8, 1.8), "Skull", glow=ember, light=20),
        fin("ToothF", (0, 8.6, -9.75), DC_FRONT, (8, 6), "Snout", "front", 0.6),
    ]
    b += pair("Tooth", (2.2, 8.0, -5.0), (2.3, 6.7, -5.2), parent="Snout", mask=DC_TOP, thick=0.5)
    b += fins("Horn", (3.0, 12.0, 3.4), DC_HORN, (2, 18), "Skull", thick=1.33)
    b += fins("Spike", (3.9, 9.4, 5.2), DC_HORN2, (1, 9), "Skull", thick=1.0)
    for sd, sg in (("L", -1), ("R", 1)):
        b += [
            cube("Arm" + sd, (sg * 4.2, 3.8, -2.4), (sg * 5.9, 3.8, -3.2), (4.0, 1.67, 1.67), "Body"),
            cube("Palm" + sd, (sg * 7.4, 3.9, -3.4), (sg * 7.8, 4.2, -5.2), (3.33, 4.0, 4.33), "Arm" + sd),
            Box("Pinch" + sd, (sg * 7.8, 5.0, -7.0), pinned(DC_PINCH, "side", (16, 6), (sg * 7.8, 5.0, -7.0)), parent="Palm" + sd, mask=DC_PINCH, thick=2.33),
            Box("Thumb" + sd, (sg * 7.8, 3.2, -7.0), pinned(DC_THUMB, "side", (13, 3), (sg * 7.8, 3.2, -7.0)), parent="Palm" + sd, mask=DC_THUMB, thick=2.0),
        ]
        for k, z in enumerate((-0.4, 1.8, 3.8)):
            b += [cube(f"Leg{k + 1}{sd}", (sg * 4.4, 3.8, z), (sg * 6.1, 3.8, z), (4.0, 1.33, 1.5), "Body"),
                  cube(f"Shin{k + 1}{sd}", (sg * 7.8, 3.9, z), (sg * 7.9, 2.0, z), (1.0, 4.0, 1.17), f"Leg{k + 1}{sd}")]
    return b


def bone_shade(c, b, P):
    """old bone cut from a mask: lit along its upper edges, brown and cracked below"""
    on = lambda i, j: 0 <= j < c.h and 0 <= i < c.w and b.mask[j][i] != "."
    for j in range(c.h):
        for i in range(c.w):
            if not on(i, j):
                continue
            up = next((k for k in range(1, 9) if not on(i, j - k)), 9)
            dn = next((k for k in range(1, 9) if not on(i, j + k)), 9)
            edge = not on(i - 1, j) or not on(i + 1, j)
            c.put(i, j, P["bone_hi"] if up <= 2 else P["bone_lo"] if dn == 1 else P["bone_mid"] if dn == 2 or edge else P["bone"])


def dragon_crab_paint(c, box, P):
    top, back, belly, hi, ink = P["top"], P["back"], P["belly"], P["hi"], P["ink"]
    b = P["_b"][box]
    if box in ("Skull", "Snout"):
        bone_shade(c, b, P)
        cracks = [(14, 3, 17, 7), (17, 7, 16, 9), (21, 6, 23, 11), (6, 3, 8, 6)] if box == "Skull" else [(12, 5, 15, 8), (15, 8, 14, 10), (20, 4, 23, 8)]
        for q in cracks:
            line(c, *q, P["bone_lo"])
        return
    if box == "ToothF":
        bone_shade(c, b, P)
        for j in range(6, c.h):
            c.row(j, P["bone"] if j == 6 else P["bone_hi"])
        return
    if box.startswith("Tooth"):
        c.fill(P["bone_hi"])
        c.row(0, P["bone_mid"])
        c.row(1, P["bone"])
        return
    if box.startswith(("Horn", "Spike")):
        for i in range(c.w):
            c.col(i, mix(P["bone_lo"], P["horn"], min(1, i / 5)) if i < c.w * 0.6 else mix(P["horn"], ink, (i / c.w - 0.6) * 2.2))
        for i in range(4, c.w - 6, 4):
            c.col(i, P["bone_lo"])
        return
    if box.startswith("Eye"):
        c.fill(top)
        c.row(0, back)
        c.rect(0, 6, c.w, c.h, back)
        return
    if box in ("Body", "Face"):
        c.countershade(top, belly, 0.68)
        if c.face != "bottom":
            for _ in range(c.w * c.h // 40):
                i, j = c.rnd.randrange(c.w), c.rnd.randrange(max(1, round(c.h * 0.6)))
                c.put(i, j, hi)
        if box == "Face" and c.face == "front":  # mouth parts under a cross little mouth
            c.row(0, back)
            m = c.w // 2
            c.rect(m - 4, 3, 8, 1, ink)
            c.rect(m - 5, 4, 1, 1, ink)
            c.rect(m + 4, 4, 1, 1, ink)
            c.rect(m - 3, 4, 6, 3, back)
            for i in (m - 3, m - 1, m + 1):
                c.rect(i, 4, 1, 3, belly)
            c.rect(2, 2, 2, 2, P["tip"])
            c.rect(c.w - 4, 2, 2, 2, P["tip"])
        return
    if box.startswith("Palm"):
        c.countershade(top, belly, 0.72)
        if c.face != "bottom":
            c.spots(hi, 4, 1)
            c.row(0, hi)
            if c.side:
                c.rect(0, 3, 3, c.h - 5, back)
        return
    if box.startswith(("Pinch", "Thumb")):
        for i in range(c.w):
            c.col(i, P["tip"] if i < c.w * 0.35 else mix(P["tip"], top, 0.5) if i < c.w * 0.45 else top)
        edge_light(c, b, mix(hi, P["tip"], 0.2), None)
        return
    # arms and legs: banded, with pale joints and ember tips
    c.fill(top)
    if box.startswith("Shin"):
        for j in range(c.h):
            c.row(j, top if j < c.h * 0.45 else back if j < c.h * 0.7 else P["tip"])
        c.row(0, hi)
    elif c.face != "top":
        c.row(-1, belly)
        c.row(0, hi)


P_CRAB = dict(top=(126, 76, 196), back=(74, 40, 128), belly=(222, 176, 240), hi=(180, 126, 246), tip=(255, 138, 44), ink=(34, 18, 48), bone=(236, 220, 182), bone_hi=(255, 248, 224), bone_mid=(204, 178, 134), bone_lo=(140, 108, 80),
              horn=(196, 154, 104), lid=(74, 40, 128))


# ================================================================ TREASURE MIMIC
TM_TOP = needles(34, {0: 6, 4: 3, 8: 5, 13: 3, 20: 3, 25: 5, 29: 3, 33: 6}, 7, up=False)
TM_LOW = needles(32, {2: 4, 6: 5, 11: 3, 20: 3, 25: 5, 29: 4}, 6)
TM_SIDE = needles(18, {1: 3, 5: 5, 9: 3, 13: 4, 16: 2}, 6, up=False)
TM_SIDE2 = needles(17, {3: 4, 7: 3, 11: 4}, 5)
TM_CROWN = art("""
#...##...#
##..##..##
##.####.##
##########
##########
""")


def treasure_mimic():
    b = [
        cube("Chest", (0, 5.6, 0), (0, 5.9, 0), (11.33, 5.0, 8.0)),
        cube("Gold", (0, 8.3, 0), (0, 8.7, 0.6), (9.6, 1.0, 5.6), "Chest"),
        cube("Pile", (0, 9.0, 0), (0.8, 9.5, 1.4), (6.0, 1.0, 3.2), "Gold"),
        cube("Gem", (0, 9.0, 0), (-3.2, 9.6, 0.4), (1.3, 1.5, 1.3), "Gold", glow=(255, 40, 80), light=10),
        cube("Lid", (0, 8.6, 4.0), (0, 9.75, 0), (12.0, 2.33, 8.67), "Chest"),
        cube("LidTop", (0, 10.8, 0), (0, 11.4, 0), (11.67, 1.33, 6.67), "Lid"),
        cube("LidCap", (0, 12.0, 0), (0, 12.2, 0), (11.33, 0.8, 4.0), "LidTop"),
        cube("Lock", (0, 9.6, -4.3), (0, 9.2, -4.6), (2.67, 3.0, 0.8), "Lid"),
        fin("Crown", (3.4, 12.5, -0.4), TM_CROWN, (5, 5), "LidCap", "front", 2.67),
        fin("TeethTop", (0, 8.7, -4.1), TM_TOP, (17, 0), "Lid", "front", 0.4),
        fin("TeethLow", (0, 8.3, -3.7), TM_LOW, (16, 6), "Chest", "front", 0.4),
        cube("EyeL", (-2.4, 9.0, -1.6), (-2.4, 10.3, -1.8), (2.67, 2.67, 1.67), "Chest"),
        cube("EyeR", (2.4, 9.0, -1.6), (2.4, 10.3, -1.8), (2.67, 2.67, 1.67), "Chest"),
        cube("Tongue1", (0, 8.8, -1.6), (0, 8.9, -3.6), (3.67, 0.8, 4.33), "Chest"),
        cube("Tongue2", (0, 8.9, -5.5), (0, 8.9, -7.2), (3.67, 0.73, 3.67), "Tongue1"),
        cube("Tongue3", (0, 8.9, -8.8), (0, 8.9, -10.0), (3.0, 0.67, 3.0), "Tongue2"),
    ]
    b += pair("SideTop", (5.75, 8.7, -1.0), (5.75, 7.85, -1.2), parent="Lid", mask=TM_SIDE, thick=0.4)
    b += pair("SideLow", (5.4, 8.3, -1.0), (5.4, 9.0, -0.8), parent="Chest", mask=TM_SIDE2, thick=0.4)
    for n, x, z in (("F", 4.4, -2.6), ("B", 4.4, 2.8)):
        b += pair("Leg" + n, (x, 4.2, z), (x, 2.9, z), size=(2.0, 3.67, 2.0), parent="Chest")
        for sd, sg in (("L", -1), ("R", 1)):
            b.append(cube("Toe" + n + sd, (sg * x, 1.4, z), (sg * x, 0.0, z), (1.4, 3.33, 1.4), "Leg" + n + sd))
    for sd, sg in (("L", -1), ("R", 1)):
        b += [cube("Arm1" + sd, (sg * 5.15, 5.6, -2.0), (sg * 5.15, 7.6, -2.0), (1.67, 4.67, 1.67), "Chest"),
              cube("Arm2" + sd, (sg * 5.15, 9.6, -2.0), (sg * 5.15, 11.4, -2.0), (1.33, 4.0, 1.33), "Arm1" + sd),
              cube("Arm3" + sd, (sg * 5.15, 13.1, -2.0), (sg * 5.15, 14.6, -2.0), (1.0, 3.67, 1.0), "Arm2" + sd)]
    return b


def coins(c, P):
    """a heap of round coins, a few gems and white glints"""
    c.fill(P["gold_lo"])
    for j in range(0, c.h, 2):
        for i in range(-(j // 2 % 2) * 2, c.w, 4):
            c.rect(i, j, 3, 2, P["gold"])
            c.rect(i, j, 2, 1, P["gold_hi"])
    for col in ((90, 230, 255), (255, 70, 110), (110, 240, 130), WHITE, WHITE):
        if c.w > 6 and c.rnd.random() < 0.8:
            c.rect(c.rnd.randrange(c.w - 1), c.rnd.randrange(c.h), 2, 1, col, True)


def treasure_mimic_paint(c, box, P):
    wood, w2, w3 = P["wood"], P["wood_hi"], P["wood_lo"]
    gold, ghi, glo, ink = P["gold"], P["gold_hi"], P["gold_lo"], P["ink"]
    if box.startswith(("Teeth", "Side")):  # gold teeth, a bright glint on each
        lit(c, gold)
        c.row(0 if "Top" in box else -1, P["gum"])
        for i in range(c.w):
            c.put(i, 1 if "Top" in box else -2, glo, True)
            if (i * 7) % 5 < 2:
                c.put(i, 2 if "Top" in box else -3, ghi, True)
        return
    if box in ("Gold", "Pile"):
        return coins(c, P)
    if box in ("Chest", "Lid", "LidTop", "LidCap"):
        c.fill(wood)
        if c.face in ("top", "front", "back"):
            for j in range(c.h):
                c.row(j, w2 if j % 5 == 0 else w3 if j % 5 == 4 else wood)
            for j in range(0, c.h, 5):
                k = c.rnd.randrange(3, max(4, c.w - 4))
                c.rect(k, j, 1, 4, w3)
            for i in (5, c.w - 9):  # gold straps
                c.rect(i, 0, 4, c.h, gold)
                c.rect(i, 0, 1, c.h, ghi)
                c.rect(i + 3, 0, 1, c.h, glo)
                for j in range(2, c.h, 5):
                    c.put(i + 1, j, WHITE)
        elif c.side:
            for j in range(c.h):
                c.row(j, w2 if j % 5 == 0 else w3 if j % 5 == 4 else wood)
        if c.face == "bottom":
            c.fill(P["throat"] if box == "Lid" else w3)
            if box == "Lid":  # ridged palate
                c.stripes(P["gum"], 4, 1, vertical=False)
        elif c.face == "top" and box == "Chest":
            c.fill(P["throat"])
        elif c.face != "top":  # gold rim
            if box in ("Chest", "Lid"):
                j = 0 if box == "Chest" else -1
                c.row(j, ghi if box == "Chest" else glo)
                c.row(j + 1 if box == "Chest" else j - 1, gold)
            if box == "Chest":
                c.row(-1, glo)
                c.row(-2, gold)
            for i in (0, 1, -1, -2):
                c.col(i, gold if i in (1, -2) else glo)
    elif box == "Lock":
        metal(c, gold, ghi, glo)
        if c.face == "front":
            c.border(glo)
            c.row(0, ghi)
            c.rect(c.w // 2 - 1, 3, 2, 2, ink)
            c.rect(c.w // 2 - 1 + 0, 5, 2, 2, ink)
            c.rect(c.w // 2 - 2, 3, 4, 2, ink)
    elif box == "Crown":
        c.fill(gold)
        c.row(0, ghi)
        c.row(1, ghi)
        c.row(-1, glo)
        for i, col in ((1, (90, 230, 255)), (4, (255, 60, 100)), (5, (255, 60, 100)), (8, (110, 240, 130))):
            c.put(i, 3, col, True)
    elif box.startswith("Eye"):
        c.fill(P["back"])
        c.row(0, ink)
    elif box.startswith("Tongue"):
        c.fill(P["tongue"])
        if c.face == "top":
            c.rect(c.w // 2, 0, 1, c.h, P["tongue_lo"])
            c.col(0, P["tongue_hi"])
            c.col(-1, P["tongue_hi"])
            for j in range(1, c.h, 3):
                c.put(2, j, P["tongue_hi"])
                c.put(-3, j, P["tongue_hi"])
        elif c.face == "bottom":
            c.fill(P["tongue_lo"])
    else:  # tentacles: teal, pale suckers underneath
        c.fill(P["top"])
        for j in range(c.h):
            for i in range(c.w):
                if c.face == "front":
                    c.put(i, j, P["sucker"] if j % 3 < 2 and 0 < i < c.w - 1 else P["belly"])
                elif j % 5 == 4:
                    c.put(i, j, P["back"])
                elif (i * 5 + j * 3) % 11 == 0:
                    c.put(i, j, P["hi"])


P_MIMIC = dict(top=(40, 176, 160), back=(20, 104, 116), belly=(160, 236, 206), hi=(110, 226, 196), sucker=(255, 190, 214), ink=(34, 16, 26), wood=(158, 92, 50), wood_hi=(196, 126, 70), wood_lo=(104, 56, 38),
               gold=(250, 186, 44), gold_hi=(255, 232, 130), gold_lo=(184, 112, 28), throat=(78, 14, 50), gum=(150, 30, 76), tongue=(236, 62, 124), tongue_hi=(255, 128, 166), tongue_lo=(176, 32, 96), lid=(20, 104, 116))


# ================================================================ SEA DRAKE
def scallop(points, sag=0.32):
    """a torn-sail edge: arcs hung between the points"""
    out = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        for q in range(8):
            t = q / 8
            lift = 4 * t * (1 - t) * sag * math.hypot(x1 - x0, y1 - y0)
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t - lift))
    return out + [points[-1]]


SD_TIPS = [(0, 24), (9, 30), (19, 31), (28, 27), (34, 17)]
SD_WRIST = (15, 2)
SD_WING = poly(34, 31, [(0, 9), (7, 6.4), SD_WRIST, (20, 2.2), (27, 6), (32, 12)] + scallop(SD_TIPS)[::-1])
SD_HORN = strokes(17, 13, [(1, 10.6, 1.8), (6, 9.4, 1.6), (11, 6.6, 1.2), (15, 1.6, 0.7)])
SD_EAR = poly(12, 14, [(0, 6), (4, 1), (12, 0), (8.4, 4), (12, 6.4), (8, 8), (10, 13), (4, 11), (0, 9)])
SD_FLUKE = poly(23, 13, [(11.5, 0), (15, 2), (22, 5), (23, 12), (18, 9), (14, 9), (11.5, 13), (9, 9), (5, 9), (0, 12), (1, 5), (8, 2)])
SD_SPINE = poly(14, 6, [(0, 6), (3, 1), (4, 4), (8, 0), (9, 4), (13, 1), (14, 6)])
SD_FOOT = art("""
..###...
.#####..
.######.
########
##.##.##
#..#...#
""")
SD_TOP = needles(9, {0: 4, 3: 2, 6: 3}, 5, up=False)


def sea_drake():
    b = [
        cube("Body", (0, 5.6, 0), (0, 5.6, 0.2), (5.0, 4.67, 7.0)),
        cube("Neck1", (0, 6.4, -2.6), (0, 7.2, -4.2), (3.67, 3.67, 4.0), "Body"),
        cube("Neck2", (0, 8.2, -5.4), (0, 9.3, -6.2), (3.0, 4.0, 3.0), "Neck1"),
        cube("Head", (0, 10.7, -6.4), (0, 11.6, -8.0), (5.0, 3.67, 4.67), "Neck2"),
        cube("Snout", (0, 10.9, -10.2), (0, 10.8, -11.6), (3.33, 2.0, 2.67), "Head"),
        cube("Jaw", (0, 9.9, -7.0), (0, 9.35, -9.9), (3.0, 0.9, 5.33), "Head"),
        fin("Fire", (0, 10.4, -12.5), FIRE_JET, (0, 3.5), "Snout", thick=1.4, glow=(255, 130, 20)),
        cube("T1", (0, 5.6, 3.4), (0, 5.6, 5.2), (3.67, 3.67, 4.33), "Body"),
        cube("T2", (0, 5.6, 7.1), (0, 5.6, 8.7), (2.67, 2.67, 4.0), "T1"),
        cube("T3", (0, 5.6, 10.5), (0, 5.6, 12.0), (1.67, 1.67, 3.67), "T2"),
        fin("Fluke", (0, 5.6, 13.6), SD_FLUKE, (11.5, 1), "T3", "top", 0.6),
        fin("SpineN", (0, 9.8, -4.8), rot(SD_SPINE), (0, 6), "Neck2", thick=0.6),
        fin("SpineA", (0, 7.9, 0.4), SD_SPINE, (7, 6), "Body", thick=0.6),
        fin("SpineB", (0, 7.4, 5.2), SD_SPINE, (7, 6), "T1", thick=0.6),
        fin("SpineC", (0, 6.9, 8.8), SD_SPINE, (7, 6), "T2", thick=0.6),
    ]
    b += pair("Tooth", (1.5, 10.1, -11.0), (1.5, 9.4, -11.3), parent="Snout", mask=SD_TOP, thick=0.33)
    b += fins("Horn", (1.7, 13.2, -7.2), SD_HORN, (2, 11), "Head", thick=0.9)
    b += fins("Ear", (2.4, 11.6, -6.6), SD_EAR, (0, 7), "Head", thick=0.4)
    b += wings(SD_WING, (0, 10, 21, 34), (1.0, 0.73, 0.5), 2.0, 7.4, -4.4)
    b += fins("Paw", (2.2, 3.8, -2.0), SD_FOOT, (4, 1), "Body", "front", 1.0)
    b += fins("Foot", (1.9, 3.8, 2.6), SD_FOOT, (4, 1), "Body", "front", 1.0)
    return b


def drake_wing(P, u, v, d, up):
    """bone fingers fan out from the wrist to the points of the sail"""
    wx, wy = SD_WRIST
    for x, y in SD_TIPS[1:]:
        n = max(abs(x - wx), abs(y - wy))
        k = max(0.0, min(1.0, ((u - wx) * (x - wx) + (v - wy) * (y - wy)) / ((x - wx) ** 2 + (y - wy) ** 2)))
        if math.hypot(u + 0.5 - wx - (x - wx) * k, v + 0.5 - wy - (y - wy) * k) < 0.8:
            return P["bone"] if up else P["bone_lo"]
    lead = 9 - u * 0.47 if u < 15 else 2 if u < 20 else 2 + (u - 20) * 0.72
    if v < lead + 2.6:
        return P["top"] if up else P["belly"]
    q = math.hypot(u - wx, v - wy)
    if d == 1:
        return P["w4"]
    return (P["w1"] if q < 9 else P["w2"] if q < 17 + (u + v) % 2 else P["w3"]) if up else (P["w2"] if q < 12 else P["w3"])


def sea_drake_paint(c, box, P):
    top, back, belly, hi = P["top"], P["back"], P["belly"], P["hi"]
    b = P["_b"][box]
    if box.startswith("Wing"):
        return wing_paint(c, b, lambda u, v, d: drake_wing(P, u, v, d, c.face == "top"))
    if box.startswith("Tooth"):
        return tooth_paint(c, P, False)
    if box in ("Body", "T1", "T2", "T3", "Neck1", "Neck2", "Head", "Snout"):
        scales(c, top, mix(top, hi, 0.7), mix(top, back, 0.5))
        if c.face == "top":
            scales(c, back, mix(back, top, 0.6), mix(back, P["ink"], 0.5))
        neck = box.startswith("Neck")
        if c.face == "bottom" or (neck or box == "Body") and c.face == "front":
            c.fill(belly)
            c.stripes(P["plate"], 3, 1, vertical=False)
            if c.face == "front":
                c.col(0, top)
                c.col(-1, top)
        elif c.side and box in ("Body", "T1", "T2", "T3"):
            k = round(c.h * 0.72)
            c.rect(0, k, c.w, c.h - k, belly)
            for i in range(0, c.w, 3):
                c.rect(i, k, 1, c.h - k, P["plate"])
        elif c.side and neck:
            c.rect(0, 0, 2, c.h, belly)
        if box in ("Head", "Snout"):
            if c.face == "bottom":
                c.fill(P["mouth"])
            elif c.face != "top":
                c.row(-1, P["gum"])
                c.row(-2, belly)
            if box == "Snout" and c.face == "front":
                c.rect(2, 1, 2, 1, P["ink"])
                c.rect(c.w - 4, 1, 2, 1, P["ink"])
            if box == "Head" and c.side:
                c.rect(8, 7, 3, 2, P["w2"])
                for k in range(7):  # bold brow
                    c.put(k, 0 if k > 4 else 1, P["ink"])
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 1, 3, 3, c.h - 6, P["tongue"])
        elif c.face in ("front", "left", "right"):
            c.row(0, P["gum"])
            if c.face == "front":
                c.put(1, 0, IVORY, True)
                c.put(-2, 0, IVORY, True)
    elif box.startswith("Horn"):
        for i in range(c.w):
            c.col(i, mix(P["bone_lo"], P["bone"], min(1, i / 9)))
        for i in range(3, 13, 3):
            c.col(i, P["bone_lo"])
    elif box.startswith(("Paw", "Foot")):
        c.fill(top)
        c.row(0, hi)
        c.row(-1, IVORY)
        c.row(-2, IVORY)
    else:  # spines, ears and the fluke are made of the same sail as the wings
        for j in range(c.h):
            for i in range(c.w):
                k = {"S": c.h - 1 - j, "E": i, "F": j}[box[0]] / {"S": c.h, "E": c.w, "F": c.h}[box[0]]
                if box == "SpineN":
                    k = i / c.w
                c.put(i, j, P["w1"] if k < 0.3 else P["w2"] if k < 0.65 else P["w3"])
        if box == "Fluke":
            for i in range(c.w):
                for j in range(c.h):
                    if abs(abs(i + 0.5 - 11.5) - j * 0.95) < 0.9:
                        c.put(i, j, P["bone"])


P_SEADRAKE = dict(top=(44, 124, 232), back=(28, 70, 176), belly=(255, 236, 188), plate=(236, 196, 130), hi=(116, 194, 255), ink=(14, 24, 70), w1=(255, 220, 96), w2=(255, 162, 48), w3=(240, 100, 40), w4=(180, 48, 44),
                  bone=(255, 244, 214), bone_lo=(206, 168, 110), mouth=(190, 40, 76), tongue=(255, 130, 150), gum=(110, 20, 60), tooth=IVORY, lid=(28, 70, 176))


# ================================================================ ELDER SEA DRAGON (the boss)
ED_ANTLER = strokes(34, 30, [(1.8, 26, 2.3), (7, 24, 2.1), (13, 21, 1.8), (20, 17, 1.6), (26, 10, 1.3), (29, 3, 0.8)],
                    [(9, 23, 1.5), (9.6, 16, 1.3), (8, 9, 0.8)], [(17, 18.6, 1.4), (17, 10, 1.1), (15, 4, 0.7)], [(22, 15.6, 1.2), (29, 15, 1.0), (33, 12, 0.7)])
ED_EAR = poly(22, 25, [(0, 10), (5, 4), (11, 3), (20, 0), (16, 6), (22, 8), (17, 12), (22, 17), (15, 17), (17, 24), (9, 20), (5, 18), (0, 15)])
ED_WHISK = strokes(40, 18, [(0.8, 5, 1.2), (6, 10, 1.15), (14, 14, 1.1), (22, 12, 1.0), (29, 6, 0.95), (35, 3, 0.8), (39, 6, 0.6)])
def ruff(w, h, x0, y0, tips):
    """a burning wheel of hair seen from the front: tips = (degrees from straight up, length in px), mirrored left and right"""
    pts = []
    ring = [(-a, q) for a, q in tips[::-1] if a] + list(tips)
    for n, (a, q) in enumerate(ring):
        nxt = ring[(n + 1) % len(ring)][0] + (360 if n + 1 == len(ring) else 0)
        for deg, d in ((a, q), ((a + nxt) / 2, 11.5)):
            pts.append((x0 + math.sin(math.radians(deg)) * d, y0 - math.cos(math.radians(deg)) * d))
    return poly(w, h, pts)


ED_RUFF = ruff(52, 50, 26, 25, ((0, 23), (22, 19), (44, 25), (66, 20), (90, 25.6), (112, 20), (134, 25), (157, 17)))
ED_MANE2 = poly(26, 34, [(0, 0), (6, 0), (19, 1), (12, 5), (25, 8), (14, 12), (26, 17), (13, 19), (22, 26), (11, 25), (12, 33), (0, 28)])
ED_BEARD = poly(15, 14, [(0, 0), (14, 0), (15, 3), (12, 5), (13, 9), (10, 7), (9, 14), (6, 7), (4, 10), (3, 5)])
ED_SPINE = poly(22, 17, [(0, 17), (4, 6), (6.6, 11), (12, 0), (14, 9), (20, 4), (21, 12), (22, 17)])
ED_TAIL = poly(27, 35, [(0, 14), (6, 11), (12, 3), (20, 0), (17, 6), (24, 7), (19, 12), (27, 17.5), (19, 23), (24, 28), (17, 29), (20, 35), (12, 32), (6, 24), (0, 21)])
ED_FIN = poly(31, 24, [(0, 3), (8, 0), (17, 1), (28, 6), (22, 8), (31, 13), (23, 14), (27, 20), (18, 17), (18, 24), (10, 17), (5, 18), (0, 11)])
ED_TOP = needles(28, {1: 10, 5: 4, 8: 5, 12: 7, 16: 4, 19: 5, 23: 4}, 12, up=False)
ED_LOW = needles(27, {3: 8, 7: 4, 10: 5, 14: 3, 17: 5, 21: 3}, 9)
ED_CORE = disc(11)


def elder_sea_dragon():
    molten = (255, 128, 20)
    b = [
        cube("Body", (0, 5.0, 0.4), (0, 5.0, 0.4), (8.33, 8.67, 8.33)),
        fin("Core", (0, 5.2, -4.0), ED_CORE, (5.5, 5.5), "Body", "front", 1.6, glow=molten, light=34),
        cube("Neck1", (0, 7.0, -1.8), (0, 10.0, -2.6), (6.67, 7.33, 6.33), "Body"),
        cube("Neck2", (0, 12.6, -3.0), (0, 15.4, -3.6), (5.67, 6.67, 5.33), "Neck1"),
        cube("Head", (0, 18.0, -4.0), (0, 19.4, -6.6), (7.33, 5.0, 7.33), "Neck2"),
        cube("Snout", (0, 18.4, -10.0), (0, 18.5, -13.0), (5.0, 3.33, 6.33), "Head"),
        cube("Nose", (0, 20.0, -14.6), (0, 20.5, -14.9), (4.0, 1.33, 2.33), "Snout"),
        cube("Jaw", (0, 16.8, -4.8), (0, 15.9, -10.4), (5.0, 1.67, 11.0), "Head"),
        cube("Brow", (0, 20.8, -8.0), (0, 21.0, -8.1), (8.67, 1.33, 5.0), "Head"),
        cube("Gaze", (0, 19.4, -9.2), (0, 19.4, -9.2), (7.8, 1.5, 2.33), "Head", glow=(255, 200, 30), light=12),
        cube("Slit", (0, 19.4, -9.2), (0, 19.4, -9.0), (7.86, 1.56, 0.67), "Gaze"),
        fin("ManeA", (0, 19.0, -3.2), ED_RUFF, (26, 25), "Head", "front", 1.33),
        fin("ManeB", (0, 16.6, -1.4), ED_MANE2, (0, 6), "Neck2", thick=2.67),
        fin("Beard", (0, 15.2, -13.4), ED_BEARD, (4, 0), "Jaw", thick=2.0),
        cube("S2", (0, 5.0, 4.0), (0, 5.0, 6.4), (7.67, 8.0, 6.33), "Body"),
        cube("S3", (0, 5.0, 8.9), (0, 5.0, 11.1), (6.67, 7.0, 6.0), "S2"),
        cube("S4", (0, 5.0, 13.4), (0, 5.0, 15.5), (5.67, 5.67, 5.33), "S3"),
        cube("S5", (0, 5.0, 17.7), (0, 5.0, 19.7), (4.33, 4.33, 5.0), "S4"),
        cube("S6", (0, 5.0, 21.7), (0, 5.0, 23.5), (3.0, 3.0, 4.33), "S5"),
        fin("Tail", (0, 5.0, 25.4), ED_TAIL, (1, 17.5), "S6", thick=0.8),
        fin("SpineA", (0, 8.8, 5.6), ED_SPINE, (11, 16), "S2", thick=1.33),
        fin("SpineB", (0, 8.3, 11.6), ED_SPINE, (11, 16), "S3", thick=1.33),
    ]
    b += fins("Antler", (2.4, 21.6, -5.4), ED_ANTLER, (3, 27), "Head", thick=1.2)
    b += fins("Ear", (3.6, 19.4, -4.6), ED_EAR, (0, 12.5), "Head", thick=0.6)
    b += fins("Whisk", (2.5, 18.2, -14.6), ED_WHISK, (0, 5), "Snout", thick=0.5)
    b += pair("ToothTop", (2.3, 17.0, -11.6), (2.35, 15.2, -11.7), parent="Snout", mask=ED_TOP, thick=0.5)
    b += pair("ToothLow", (2.1, 16.7, -10.6), (2.1, 18.0, -10.9), parent="Jaw", mask=ED_LOW, thick=0.5)
    b += fins("Fin", (4.0, 4.0, -1.2), ED_FIN, (0, 6), "Body", "top", 0.8)
    return b


def jade_fin(c, b, P, u0, v0, box):
    """a frilled fin: gold rays fanning out of its root (u0, v0), jade skin between, a pale lip"""
    on = lambda i, j: 0 <= j < c.h and 0 <= i < c.w and b.mask[j][i] != "."
    for j in range(c.h):
        for i in range(c.w):
            if not on(i, j):
                continue
            x = c.w - 1 - i if u0 is None else i
            x, y = i + 0.5 - (c.w if u0 == "far" else 0), j + 0.5 - v0
            a = math.atan2(y, abs(x) + 0.001)
            q = math.hypot(x, y)
            ray = abs((a / 0.34) % 1 - 0.5) < 0.2 and q > 4
            edge = not all(on(i + p, j + r) for p, r in ((1, 0), (-1, 0), (0, 1), (0, -1))) and q > 6
            c.put(i, j, P["gold_hi"] if edge else P["gold"] if ray else P["j1"] if q < c.w * 0.38 else P["j2"] if q < c.w * 0.7 + (i + j) % 2 else P["j3"])


def elder_paint(c, box, P):
    top, back, belly, hi, ink = P["top"], P["back"], P["belly"], P["hi"], P["ink"]
    gold, ghi, glo = P["gold"], P["gold_hi"], P["gold_lo"]
    b = P["_b"][box]
    if box.startswith("Tooth"):
        lit(c, IVORY)
        k = 0 if "Top" in box else -1
        c.row(k, P["gum"])
        for i in range(c.w):
            c.put(i, 1 if k == 0 else -2, mix(IVORY, glo, 0.4), True)
        return
    if box == "Slit":
        return lit(c, (40, 8, 20))
    if box in ("Body", "Neck1", "Neck2", "S2", "S3", "S4", "S5", "S6"):
        neck = box.startswith("Neck")
        if c.face == "bottom" and not neck:
            c.fill(belly)
            return c.stripes(P["plate"], 4, 1, vertical=False)
        if c.face == "top" or neck and c.face == "back":  # obsidian plates down the back, gold seams
            c.fill(back)
            for j in range(c.h):
                for i in range(c.w):
                    if (j + abs(i - c.w // 2) // 2) % 5 == 0:
                        c.put(i, j, P["obs_hi"])
            c.col(0, gold)
            c.col(-1, gold)
            return
        if neck and c.face == "front" or box == "Body" and c.face == "front":
            c.fill(belly)
            c.stripes(P["plate"], 4, 1, vertical=False)
            c.stripes(ghi, 4, 1, start=1, vertical=False)
            for i in (0, 1, -1, -2):
                c.col(i, top)
            if box == "Body":  # the heart-pearl sits in a gold ring, light cracks run out of it
                x0, y0 = c.w / 2, 12.4
                for j in range(c.h):
                    for i in range(2, c.w - 2):
                        q, a = math.hypot(i + 0.5 - x0, j + 0.5 - y0), math.atan2(j + 0.5 - y0, i + 0.5 - x0)
                        if q < 7.4:
                            c.put(i, j, gold if q > 6.4 else ink)
                        elif abs((a / TAU * 8) % 1 - 0.5) < 0.13:
                            c.put(i, j, P["ember"], True)
            return
        scales(c, top, mix(top, hi, 0.8), mix(top, P["j3"], 0.7), 6, 4)
        for j in range(0, c.h):  # a gold scale here and there
            for i in range(0, c.w):
                if j % 4 == 0 and h2(box, i // 6, j // 4) < 0.10 and 0 < (i + (j // 4 % 2) * 3) % 6 < 5:
                    c.put(i, j, ghi)
        if c.side and not neck:
            c.row(0, back)
            c.row(1, back)
            c.row(2, gold)
            k = round(c.h * 0.74)
            c.row(k - 1, gold)
            c.rect(0, k, c.w, c.h - k, belly)
            for i in range(0, c.w, 4):
                c.rect(i, k, 1, c.h - k, P["plate"])
        if neck and c.side:
            c.rect(0, 0, 3, c.h, belly)
            for j in range(0, c.h, 4):
                c.rect(0, j, 3, 1, P["plate"])
            c.col(3, gold)
            c.col(-1, back)
            c.col(-2, gold)
    elif box in ("Head", "Snout", "Nose"):
        scales(c, top, mix(top, hi, 0.8), mix(top, P["j3"], 0.7), 6, 4)
        if c.face == "bottom":
            c.fill(P["mouth"])
            c.stripes(mul(P["mouth"], 0.75), 4, 1, start=1, vertical=False)
        elif c.face == "top":
            c.fill(back)
            c.rect(c.w // 2 - 1, 0, c.w - 2 * (c.w // 2 - 1), c.h, gold)
            c.col(0, gold)
            c.col(-1, gold)
        else:
            c.row(0, hi)
            if box != "Nose":
                c.row(-1, P["gum"])
                c.row(-2, gold)
            if box == "Head" and c.side:
                c.rect(0, 0, 11, 9, ink)  # deep socket behind the burning eye
                for i, j in ((13, 9), (16, 7), (19, 9), (15, 11)):
                    c.rect(i, j, 2, 1, ghi)
            if box == "Head" and c.face == "front":
                c.rect(0, 0, c.w, 9, ink)
            if box == "Nose":
                c.fill(top)
                c.row(0, ghi)
                if c.face == "front":
                    c.rect(1, 1, 3, 2, ink)
                    c.rect(c.w - 4, 1, 3, 2, ink)
                    c.put(2, 2, P["ember"], True)
                    c.put(-3, 2, P["ember"], True)
    elif box == "Brow":
        c.fill(back)
        if c.face == "top":
            c.border(gold)
            c.stripes(P["obs_hi"], 4, 1, start=2)
        elif c.face != "bottom":
            c.row(0, ghi)
            c.row(-1, gold)
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 2, 4, 5, c.h - 9, P["ember"], True)
            c.rect(c.w // 2, 6, 1, c.h - 12, ghi, True)
        elif c.face == "bottom":
            c.stripes(P["plate"], 4, 1, vertical=False)
        elif c.face != "back":
            c.row(0, P["gum"])
            c.row(1, gold)
            c.rect(0, 2, c.w, 1, top)
    elif box.startswith("Antler"):
        for i in range(c.w):
            for j in range(c.h):
                k = i / c.w * 0.5 + (1 - j / c.h) * 0.5
                c.put(i, j, glo if k < 0.14 else gold if k < 0.6 else ghi)
        edge_light(c, b, ghi, glo)
    elif box.startswith("Whisk"):
        for i in range(c.w):
            c.col(i, gold if i % 6 else glo)
            if i > c.w - 8:
                c.col(i, P["ember"])
    elif box == "ManeA":  # the ruff: dark at the face, pale at the tips, every lock with its own shadow line
        for j in range(c.h):
            for i in range(c.w):
                x, y = i + 0.5 - c.w / 2, j + 0.5 - c.h / 2
                k, q = math.hypot(x, y) / 25, (math.degrees(math.atan2(y, x)) + math.hypot(x, y) * 1.1) % 15
                col = P["m1"] if k < 0.50 else P["m2"] if k < 0.72 else P["m3"]
                c.put(i, j, mul(col, 0.8) if q < 4 else col)
    elif box.startswith("Mane") or box == "Beard":
        for j in range(c.h):
            for i in range(c.w):
                k = (i + j * 0.45 if box != "Beard" else j * 1.5) / c.w
                q = (j - i * 0.25) % 4 if box != "Beard" else (i + j * 0.3) % 4
                col = P["m1"] if k < 0.3 else P["m2"] if k < 0.65 else P["m3"]
                c.put(i, j, mul(col, 0.8) if q < 1 else col)
    elif box.startswith("Ear"):
        jade_fin(c, b, P, 0, 12.5, box)
    elif box == "Tail":
        jade_fin(c, b, P, 0, 17.5, box)
    elif box.startswith("Fin"):
        jade_fin(c, b, P, "far" if box.endswith("L") else 0, 6, box)
    elif box.startswith("Spine"):
        for j in range(c.h):
            c.row(j, ghi if j < 3 else gold if j < 8 else glo if j < 11 else back)
        on = lambda i, j: 0 <= j < c.h and 0 <= i < c.w and b.mask[j][i] != "."
        for j in range(c.h):
            for i in range(c.w):
                if on(i, j) and not on(i, j - 1):
                    c.put(i, j, gold if j > 3 else ghi)


P_ELDER = dict(top=(44, 164, 122), back=(38, 34, 54), belly=(248, 214, 134), plate=(204, 148, 66), hi=(132, 236, 176), ink=(18, 14, 28), obs_hi=(92, 86, 122), j1=(150, 244, 190), j2=(54, 190, 142), j3=(18, 104, 100),
               gold=(236, 172, 50), gold_hi=(255, 226, 116), gold_lo=(158, 94, 30), ember=(255, 130, 30), mouth=(150, 24, 40), gum=(100, 16, 40), m1=(20, 120, 132), m2=(40, 190, 186), m3=(170, 250, 220), lid=(38, 34, 54))


# ================================================================ MOTION
def zig(t, ph=0.0, k=2.2):
    """a sine that darts from side to side and hangs at each end"""
    return math.tanh(k * s(t, ph)) / math.tanh(k)


def flick(t, seed, n, amp):
    """jumps to a new place n times in a loop: electricity"""
    return (h2("flick", seed, int(t * n + 1e-6) % n) - 0.5) * 2 * amp


def bump(t, a, b):
    """0 .. 1 .. 0 between a and b"""
    return math.sin(math.pi * max(0.0, min(1.0, (t - a) / (b - a)))) ** 2


def gate(t, a, b, e=0.03):
    """switches on at a and off at b"""
    return max(0.0, min(1.0, (t - a) / e)) * max(0.0, min(1.0, (b - t) / e))


def level(*parts):
    """(box, yaw, pitch[, roll]) from the body outwards, each as seen from the body: the parents' turns are taken out again"""
    out, last = {}, Matrix.Identity(3)
    for n, yaw, pitch, *roll in parts:
        w = Matrix.Rotation(yaw, 3, "Y") @ Matrix.Rotation(pitch, 3, "X") @ Matrix.Rotation(roll[0] if roll else 0.0, 3, "Z")
        e = (last.inverted() @ w).to_euler("ZYX")
        out[n], last = (e.x, e.y, e.z), w
    return out


def wave(t, chain, amps, lag, f=1, ph=0.0, axis=1, fn=s):
    out = {}
    for k, (n, a) in enumerate(zip(chain, amps)):
        v = [0.0, 0.0, 0.0]
        v[axis] = a * fn(f * t, ph - lag * (k + 1))
        out[n] = tuple(v)
    return out


def shake(t, a, b, beats):
    """(fading strength, wiggle) of a shudder between a and b"""
    if not a < t < b:
        return 0.0, 0.0
    return 1 - (t - a) / (b - a), math.sin((t - a) * TAU * beats)


def moved(root, *d):
    return tuple(r + (d[k] if k < len(d) else 0) for k, r in enumerate(root))


def clipset(name, swim, chase, idle, sleep, attack, wake, secs, hit=0.5, **kw):
    """secs = lengths of Swim, Chase, Idle, Sleep, Attack, Wake; hit = when the bite lands (0..1 of Attack)"""
    a = ("Swim", "Chase", "Idle", "Sleep", "Attack", "Wake")
    return ClipSet(name, [(n, "cycle" if k < 4 else "once", secs[k], f) for k, (n, f) in enumerate(zip(a, (swim, chase, idle, sleep, attack, wake)))], {"Attack": hit * secs[4]}, **kw)


def chomp(t, shut=0.62):
    """0 = shut .. 1 = wide open: opens greedily, snaps shut at `shut`"""
    t %= 1.0
    if t < shut:
        return ease_out(t / shut)
    return 1 - ease_in(min(1.0, (t - shut) / 0.16))


# ---------------------------------------------------------------- Thunder Shark: darts like lightning, never curves
TS_CHAIN = ["Rump", "Stem", "TailRim"]


def ts_fins(up, back=0.0, twist=0.0):
    return both({"PecRimR": (twist, -back, up)})


def ts_static(t, seed, amp):
    """the bolt fins buzz"""
    return {"DorsalRim": (0, 0, amp * s(9 * t, seed)), "Dorsal2": (0, amp * s(8 * t, seed + 1), 0), "Anal": (0, amp * s(8 * t, seed + 2), 0)}


def ts_swim(t, amp=1.0, jaw=0.10):
    pose = add(wave(t, TS_CHAIN, (0.20 * amp, 0.34 * amp, 0.44 * amp), 0.75, fn=zig), ts_fins(-0.18 + 0.10 * s(t, 1.0), 0.05, 0.10 * s(t, 2.0)), ts_static(t, 0, 0.05), {
        "Head": (0.03 * s(2 * t), 0.13 * amp * zig(t, 0.4), 0), "Jaw": (-jaw - 0.05 * s(t, 0.5), 0, 0)})
    return pose, (0.35 * amp * zig(t, 2.2), 0.4 + 0.18 * s(2 * t, 0.5), 0, 0.03 * s(2 * t), 0.12 * amp * zig(t, 3.5), 0.10 * amp * zig(t, 1.0))


def ts_chase(t):
    """zig, zag: the whole shark jumps from side to side and snaps on every turn"""
    g = chomp(2 * t, 0.6)
    z = zig(t, 0, 3.5)
    pose = add(wave(t, TS_CHAIN, (0.34, 0.52, 0.66), 0.85, 2, fn=zig), ts_fins(-0.05 + 0.20 * z, 0.45), ts_static(t, 1, 0.09), {
        "Head": (0.05 + 0.30 * g, 0.22 * zig(t, 0.5, 3), 0), "Jaw": (-0.05 - 0.55 * g, 0, 0)})
    return pose, (1.5 * z, 0.5 + 0.3 * s(2 * t, 1), 0.5 * s(2 * t, 2.0), -0.04, -0.34 * zig(t, 0.9, 2.5), -0.36 * zig(t, 1.1, 2.5))


def ts_idle(t):
    pose, root = ts_swim(t, 0.35, 0.08)
    k = bump(t, 0.52, 0.74)  # a jolt of static runs down its body
    w = math.sin(TAU * 15 * t)
    pose = add(pose, {"Head": (0.06 * k, 0.16 * s(t, 0.3), 0.05 * k * w), "Jaw": (-0.20 * k, 0, 0), "Rump": (0, 0.05 * k * w, 0), "Stem": (0, -0.09 * k * w, 0), "TailRim": (0, 0.16 * k * w, 0),
                      "DorsalRim": (0, 0, 0.14 * k * w)}, ts_fins(0.35 * k, 0, 0.1 * k * w))
    return pose, moved(root, 0, 0.3 * k, 0, 0.05 * k, 0, 0.03 * k * w)


def ts_sleep(t):
    b = s(t)
    pose = add(ts_fins(-0.12 - 0.03 * b, 0.10), {
        "Head": (-0.04 + 0.03 * b, 0.10, 0), "Jaw": (-0.04 - 0.05 * s(t, 0.5), 0, 0), "Rump": (-0.04, 0.24, 0), "Stem": (-0.06, 0.34, 0), "TailRim": (0, 0.36 + 0.04 * s(t, -1), 0.95),
        "Anal": (0, 0, 1.35), "DorsalRim": (0, 0, 0.10 + 0.02 * b)})
    return pose, (0, -2.45 + 0.08 * b, 0, 0, 0, 0.02)


def ts_wake(t):
    a, z = ts_sleep(0), ts_idle(0)
    jolt = (add(ts_fins(0.75, -0.2), {"Head": (0.25, 0, 0), "Jaw": (-0.15, 0, 0), "Rump": (-0.1, -0.35, 0), "Stem": (-0.1, -0.4, 0), "TailRim": (0, -0.5, 0)}), (0, 2.2, 0.8, 0.22, 0, 0))
    roar = (add(ts_fins(0.45, -0.35), {"Head": (0.42, 0, 0), "Jaw": (-0.85, 0, 0), "Rump": (0.05, 0.15, 0), "Stem": (0.05, 0.2, 0), "TailRim": (0, 0.3, 0)}), (0, 1.7, -1.0, 0.16, 0, 0))
    pose, root = keys(t, (0, a), (0.14, jolt, back_out), (0.30, jolt), (0.46, roar, back_out), (0.80, roar), (1, z))
    k, w = shake(t, 0.05, 0.95, 13)
    k = math.sin(math.pi * k)
    return add(pose, {"Head": (0, 0.06 * k * w, 0.06 * k * w), "TailRim": (0, 0.22 * k * w, 0), "DorsalRim": (0, 0, 0.16 * k * w), "Stem": (0, -0.1 * k * w, 0)}, both({"PecRimR": (0, 0, 0.12 * k * w)})), root


def ts_attack(t):
    """charges up until its fins hum, then strikes in three jags"""
    rest = ts_swim(0, 0.5)
    load = (add(ts_fins(0.55, -0.35), {"Head": (0.24, 0.15, 0), "Jaw": (-0.45, 0, 0), "Rump": (0, 0.40, 0), "Stem": (0, 0.50, 0), "TailRim": (0, 0.55, 0)}), (0.8, 1.3, 3.0, 0.20, 0.22, 0))
    jag1 = (add(ts_fins(-0.1, 0.7), {"Head": (0.36, 0.25, 0), "Jaw": (-0.85, 0, 0), "Rump": (0, -0.35, 0), "Stem": (0, -0.45, 0), "TailRim": (0, -0.5, 0)}), (-2.2, 1.0, 0.6, 0.02, -0.45, -0.35))
    jag2 = (add(ts_fins(-0.1, 0.8), {"Head": (0.42, -0.25, 0), "Jaw": (-1.0, 0, 0), "Rump": (0, 0.35, 0), "Stem": (0, 0.45, 0), "TailRim": (0, 0.5, 0)}), (1.7, 0.8, -1.6, -0.02, 0.42, 0.35))
    bite = (add(ts_fins(0.15, 0.6), {"Head": (-0.12, 0, 0), "Jaw": (0.05, 0, 0)}), (0, 0.0, -4.0, -0.12, 0, 0))
    pose, root = keys(t, (0, rest), (0.26, load, ease_out), (0.34, load), (0.40, jag1, ease_out), (0.45, jag2, ease_out), (0.5, bite, ease_in), (0.78, bite), (1, rest))
    hum = gate(t, 0.12, 0.36, 0.1)
    w = math.sin(t * TAU * 15)
    pose = add(pose, {"DorsalRim": (0, 0, 0.12 * hum * w), "TailRim": (0, 0.10 * hum * w, 0)}, both({"PecRimR": (0, 0, 0.10 * hum * w)}))
    k, w = shake(t, 0.5, 0.86, 6.5)
    pose = add(pose, {"Head": (0, 0.20 * k * w, 0), "Rump": (0, -0.28 * k * w, 0), "Stem": (0, -0.35 * k * w, 0), "TailRim": (0, -0.45 * k * w, 0)})
    return pose, moved(root, 0, 0, 0, 0, 0.26 * k * w, 0.18 * k * w)


SHARK_CLIPS = clipset("ThunderSharkClips", ts_swim, ts_chase, ts_idle, ts_sleep, ts_attack, ts_wake, (1.5, 0.9, 3.2, 4.0, 1.0, 1.4))

# ---------------------------------------------------------------- Storm Eel: a string of humming coils
SE_CHAIN = ["S2", "S3", "S4", "S5", "Tail"]
UP, DOWN = -math.pi / 2, math.pi / 2


def se_arcs(t, pose, seed=0, n=12, wild=1.0):
    """the sparks keep hold of the next coil's ball while the body bends, and never sit still"""
    y2, y3 = pose.get("S2", (0, 0, 0))[1], pose.get("S3", (0, 0, 0))[1]
    return {"ArcA": (flick(t, seed, n, 0.05), 0.52 * y2, flick(t, seed + 1, n, 1.45 * wild)), "ArcB": (flick(t, seed + 2, n, 0.05), 0.50 * y3, flick(t, seed + 3, n, 1.45 * wild))}


def se_coils(t, amp, f=1, ph=0.0, lean=0.0):
    out = {}
    for k, n in enumerate("ABC"):
        out["Coil" + n] = (lean + 0.5 * amp * s(f * t, ph - 0.9 * k), 0, amp * s(f * t, ph + 1.2 - 0.9 * k))
    return out


def se_fins(up, back=0.0, twist=0.0):
    return both({"PecR": (twist, -back, up)})


def se_swim(t, amp=1.0, jaw=0.14):
    pose = add(wave(t, SE_CHAIN, (0.26 * amp, 0.36 * amp, 0.42 * amp, 0.46 * amp, 0.5 * amp), 1.0), wave(t, SE_CHAIN, (0.05, 0.06, 0.07, 0.08, 0.08), 1.0, ph=1.6, axis=0), se_coils(t, 0.07 * amp, ph=0.4),
               se_fins(0.1 + 0.3 * s(2 * t), 0.2, 0.2 * s(2 * t, 1.2)), {"Head": (0.03 * s(t, 1), 0.24 * amp * s(t, 0.5), 0), "Jaw": (-jaw - 0.05 * s(2 * t), 0, 0)})
    pose.update(se_arcs(t, pose))
    return pose, (0.35 * amp * s(t, 2.2), 0.3 + 0.2 * s(t, 1), 0, 0.06 * s(t, 0.3), 0.20 * amp * s(t, 3.6), 0.08 * amp * s(t, 0.8))


def se_idle(t):
    """head up, listening to the coils: a charge climbs them one after the other"""
    pose, root = se_swim(t, 0.4, 0.10)
    q = {}
    for k, n in enumerate("CBA"):
        b = bump(t, 0.30 + 0.09 * k, 0.48 + 0.09 * k)
        q["Coil" + n] = (-0.10 * b, 0, 0.12 * b * math.sin(TAU * 14 * t))
    b = bump(t, 0.56, 0.80)
    pose = add(pose, q, {"Head": (0.16 + 0.10 * b, 0.14 * s(t, 1.3), 0.05 * b * math.sin(TAU * 14 * t)), "Jaw": (-0.30 * b, 0, 0), "S2": (-0.05, 0, 0), "S3": (-0.05, 0, 0)})
    return pose, moved(root, 0, 0.2, 0, 0.08)


def se_chase(t):
    g = chomp(2 * t, 0.6)
    pose = add(wave(t, SE_CHAIN, (0.44, 0.56, 0.62, 0.66, 0.7), 1.1, 2), se_coils(t, 0.14, 2, 0.4, 0.10), se_fins(0.1, 0.9), {
        "Head": (0.05 + 0.28 * g, 0.34 * s(2 * t, 0.5), 0.10 * s(t)), "Jaw": (-0.06 - 0.62 * g, 0, 0)})
    pose.update(se_arcs(t, pose, 5, 14))
    return pose, (0.4 * s(2 * t, 2.2), 0.4 + 0.3 * s(t), 0.4 * s(2 * t, 1.4), 0.06 * s(t, 1.7), 0.30 * s(2 * t, 3.6), 0.22 * s(t, 0.4))


def se_sleep(t):
    b = s(t)
    pose = add(se_fins(-0.2 - 0.04 * b, 0.3), {"Head": (-0.02 + 0.03 * b, -0.22, 0), "Jaw": (-0.04 - 0.05 * s(t, 0.5), 0, 0), "S2": (0, 0.52, 0), "S3": (0, 0.66 + 0.01 * b, 0), "S4": (0, 0.74, 0), "S5": (0, 0.70, 0), "Tail": (0, 0.45 + 0.06 * s(t, -1), 0),
                                              "ArcA": (DOWN, 0, 0), "ArcB": (DOWN, 0, 0)}, se_coils(t, 0.03, ph=-0.5))
    return pose, (0, -2.35 + 0.07 * b, 0, 0, 0, 0.03)


def se_spark(t, k):
    """0 = arcs between the balls, 1 = arcs shoot straight up"""
    return {"ArcA": (UP * k, 0, 0), "ArcB": (UP * k, 0, 0)}


def se_wake(t):
    a, z = se_sleep(0), se_idle(0)
    jolt = (add(se_fins(0.7, -0.1), {"Head": (0.32, 0, 0), "Jaw": (-0.12, 0, 0), "S2": (-0.05, -0.2, 0), "S3": (0, -0.3, 0), "S4": (0, 0.35, 0), "S5": (0, 0.4, 0), "Tail": (0, 0.5, 0)}, se_spark(t, 1), se_coils(0, 0, lean=-0.2)), (0, 1.0, 0.6, 0.18, 0, 0))
    roar = (add(se_fins(0.5, -0.4), {"Head": (0.18, 0, 0), "Jaw": (-0.85, 0, 0), "S2": (-0.22, 0.30, 0), "S3": (-0.12, -0.45, 0), "S4": (0, -0.4, 0), "S5": (0, 0.2, 0), "Tail": (0, 0.3, 0)}, se_spark(t, 1), se_coils(0, 0, lean=0.12)), (0, 1.4, -0.5, 0.40, 0, 0))
    pose, root = keys(t, (0, a), (0.13, jolt, back_out), (0.30, jolt), (0.46, roar, back_out), (0.82, roar), (1, z))
    k, w = shake(t, 0.03, 0.95, 12)
    k = math.sin(math.pi * k)
    pose = add(pose, {"Head": (0, 0.08 * k * w, 0.05 * k * w), "S3": (0, 0.1 * k * w, 0), "S5": (0, -0.2 * k * w, 0), "ArcA": (0, 0, flick(t, 1, 24, 1.5) * k), "ArcB": (0, 0, flick(t, 2, 24, 1.5) * k)},
               {"Coil" + n: (0, 0, 0.12 * k * math.sin(t * TAU * 14 + i)) for i, n in enumerate("ABC")})
    return pose, root


def se_attack(t):
    rest = se_swim(0, 0.5)
    rest = ({k: v for k, v in rest[0].items() if not k.startswith("Arc")}, rest[1])
    coil = (add(se_fins(0.5, -0.2), {"Head": (0.20, 0.10, 0), "Jaw": (-0.80, 0, 0), "S2": (-0.22, 0.55, 0), "S3": (-0.12, -0.75, 0), "S4": (0, -0.65, 0), "S5": (0, 0.3, 0), "Tail": (0, 0.5, 0)}, se_spark(t, 1), se_coils(0, 0, lean=-0.26)), (0.4, 1.2, 3.0, 0.34, -0.10, 0))
    dart = (add(se_fins(0.1, 1.0), {"Head": (0.32, 0, 0), "Jaw": (-0.95, 0, 0), "S5": (0, -0.1, 0), "Tail": (0, -0.2, 0)}, se_spark(t, 1), se_coils(0, 0, lean=0.30)), (0, 0.6, -2.8, -0.05, 0, 0))
    bite = (add(se_fins(0.3, 0.5), {"Head": (-0.08, 0, 0), "Jaw": (0.04, 0, 0)}, se_spark(t, 1), se_coils(0, 0, lean=0.22)), (0, 0.1, -3.8, -0.12, 0, 0))
    pose, root = keys(t, (0, rest), (0.32, coil, ease_out), (0.38, coil), (0.46, dart, ease_in), (0.5, bite, ease_in), (0.80, bite), (1, rest))
    k, w = shake(t, 0.5, 0.9, 12)  # the shock runs from coil to coil
    pose = add(pose, {"ArcA": (0, 0, flick(t, 1, 28, 1.5)), "ArcB": (0, 0, flick(t, 2, 28, 1.5)), "Head": (0, 0.10 * k * w, 0.12 * k * w)},
               {n: (0, 0.22 * k * math.sin((t - 0.5) * TAU * 9 - i), 0) for i, n in enumerate(SE_CHAIN)}, {"Coil" + n: (0, 0, 0.16 * k * math.sin(t * TAU * 14 + i)) for i, n in enumerate("ABC")})
    return pose, moved(root, 0, 0, 0, 0, 0, 0.12 * k * w)


STORMEEL_CLIPS = clipset("StormEelClips", se_swim, se_chase, se_idle, se_sleep, se_attack, se_wake, (1.7, 0.9, 3.8, 4.4, 1.0, 1.4))


# ---------------------------------------------------------------- Tempest Ray: the cloud always arrives a moment later
def tr_wings(t, amps, bias=(0.10, 0.06, 0.04), lag=0.9, twist=0.12, f=1, ph=0.0):
    out = {}
    for k in range(3):
        out[f"Wing{k + 1}R"] = (twist * s(f * t, ph + 1.3 - lag * k) * (k == 0), 0, bias[k] + amps[k] * s(f * t, ph - lag * k))
    return both(out)


def tr_cloud(t, amp, f=1, ph=0.0, tilt=0.0, roll=0.0):
    """the cloud wobbles like jelly behind every move, each puff in its own time"""
    j = lambda q, a=1.0: a * amp * s(f * t, ph - q)
    return {"Flash": (tilt + j(0.9, 0.7), 0, roll + j(2.2, 0.5)), "Cloud2": (j(1.5, 0.6), j(0.4, 0.5), j(1.2, 0.5)),
            "PuffL": (j(1.8), 0, j(1.0, 1.2)), "PuffR": (j(2.2), 0, -j(1.2, 1.2)), "PuffF": (j(1.4, 1.2), 0, j(2.6)), "PuffB": (j(2.4, 1.2), 0, j(1.6))}


def tr_zap(l, r):
    """1 = the bolt strikes, 0 = it hides in the cloud"""
    return {"DropL": (0, 0, 2.5 * (1 - l)), "DropR": (0, 0, -2.5 * (1 - r))}


def tr_tail(t, amp, up=0.0, f=1, ph=0.0):
    return {"Tail1": (-up + 0.4 * amp * s(f * t, ph - 1), amp * s(f * t, ph), 0), "Tail2": (-up + 0.5 * amp * s(f * t, ph - 2), 1.3 * amp * s(f * t, ph - 0.9), 0), "Tail3": (-up + 0.5 * amp * s(f * t, ph - 3), 1.6 * amp * s(f * t, ph - 1.8), 0)}


def tr_swim(t):
    pose = add(tr_wings(t, (0.28, 0.32, 0.42)), tr_cloud(t, 0.07), tr_tail(t, 0.14, 0.04), tr_zap(gate(t, 0.12, 0.42), gate(t, 0.62, 0.9)), {"Head": (0.05 * s(t, 2), 0.05 * s(t, 0.5), 0), "Jaw": (-0.10 - 0.05 * s(t), 0, 0)})
    return pose, (0, 1.9 - 0.6 * s(t, -0.35), 0, 0.05 * s(t, 1.2), 0, 0.05 * s(t, 0.4))


def tr_chase(t):
    g = chomp(2 * t, 0.6)
    z = lambda a: gate((2 * t + a) % 1, 0.1, 0.45, 0.06)
    pose = add(tr_wings(t, (0.44, 0.46, 0.56), (0.12, 0.05, 0.0), 0.95, 0.24, 2), tr_cloud(t, 0.12, 2, tilt=0.16), tr_tail(t, 0.22, 0.02, 2), tr_zap(z(0), z(0.5)), {
        "Head": (0.10 + 0.14 * g, 0.08 * s(t), 0), "Jaw": (-0.10 - 0.50 * g, 0, 0)})
    return pose, (0.3 * s(t), 2.3 - 0.8 * s(2 * t, -0.35), 0, -0.06 + 0.07 * s(2 * t, 1.3), 0.06 * s(t), 0.16 * s(t, 0.5))


def tr_idle(t):
    pose = add(tr_wings(t, (0.12, 0.16, 0.24), (0.14, 0.08, 0.05), 0.9, 0.05), tr_cloud(t, 0.05), tr_tail(t, 0.12, 0.05), {"Head": (0.04 * s(t, 1), 0.14 * s(t, 0.3), 0), "Jaw": (-0.10 - 0.05 * s(t, 1), 0, 0)})
    z = lambda a, b: max(gate(t, a, a + 0.05, 0.012), gate(t, a + 0.075, b, 0.012))  # strikes twice, like the real thing
    k, w = shake(t, 0.40, 0.62, 9)
    pose = add(pose, tr_zap(z(0.40, 0.56), z(0.84, 0.97)), {"Flash": (0, 0, 0.05 * k * w), "Cloud2": (0, 0, 0.08 * k * w), "Head": (0.10 * k, 0, 0)})
    return pose, (0, 1.4 - 0.22 * s(t, -0.3), 0, 0.02 * s(t, 1), 0, 0.03 * s(t))


def tr_sleep(t):
    b = s(t)
    pose = add(both({"Wing1R": (0, 0, -0.10 + 0.02 * b), "Wing2R": (0, 0, 0.02 + 0.03 * s(t, -0.6)), "Wing3R": (0, 0, 0.06 + 0.05 * s(t, -1.2))}), tr_cloud(t, 0.045, tilt=0.02, roll=0.05), tr_zap(0, 0),
               {"Head": (0.02 * b, 0, 0), "Jaw": (0.02, 0, 0), "Tail1": (0.12, 0.30, 0), "Tail2": (0.04, 0.55, 0), "Tail3": (0, 0.60 + 0.05 * s(t, -1), 0)})
    return pose, (0, -0.95 + 0.07 * b, 0, 0, 0, 0)


def tr_wake(t):
    a, z = tr_sleep(0), tr_idle(0)
    push = (add(both({"Wing1R": (-0.1, 0, -0.38), "Wing2R": (0, 0, -0.36), "Wing3R": (0, 0, -0.3)}), tr_zap(0, 0), {"Head": (0.2, 0, 0), "Jaw": (-0.2, 0, 0), "Flash": (-0.22, 0, 0), "Tail1": (0.05, 0, 0), "Tail2": (0.2, 0, 0)}), (0, 3.8, 0.4, 0.16, 0, 0))
    show = (add(both({"Wing1R": (0.1, 0, 0.42), "Wing2R": (0.1, 0, 0.36), "Wing3R": (0, 0, 0.34)}), tr_zap(1, 1), {"Head": (0.28, 0, 0), "Jaw": (-0.85, 0, 0), "Flash": (0.18, 0, 0), "Tail1": (-0.4, 0, 0), "Tail2": (-0.5, 0, 0), "Tail3": (-0.4, 0, 0)}), (0, 3.6, -0.6, 0.30, 0, 0))
    pose, root = keys(t, (0, a), (0.18, push, ease_out), (0.30, push), (0.48, show, back_out), (0.82, show), (1, z))
    k, w = shake(t, 0.44, 0.95, 9)
    k = math.sin(math.pi * k)
    return add(pose, {"Flash": (0, 0, 0.08 * k * w), "Cloud2": (0, 0, 0.12 * k * w), "PuffL": (0, 0, 0.2 * k * w), "PuffR": (0, 0, 0.2 * k * w), "Head": (0, 0.09 * k * w, 0), "DropL": (0, 0, 0.12 * k * w), "DropR": (0, 0, -0.12 * k * w), "Tail3": (0, 0.4 * k * w, 0)}), root


def tr_attack(t):
    """its bolt of a tail comes over the top like a scorpion's while the cloud lets go"""
    rest = (add(both({"Wing1R": (0, 0, 0.14), "Wing2R": (0, 0, 0.08), "Wing3R": (0, 0, 0.05)}), tr_zap(0, 0)), (0, 1.4, 0, 0, 0, 0))
    climb = (add(both({"Wing1R": (0.1, 0, 0.50), "Wing2R": (0, 0, 0.44), "Wing3R": (0, 0, 0.40)}), tr_zap(0, 0), {"Head": (0.28, 0, 0), "Jaw": (-0.7, 0, 0), "Flash": (0.20, 0, 0), "Tail1": (-0.10, 0, 0), "Tail2": (0.12, 0, 0), "Tail3": (0.15, 0, 0)}), (0, 4.6, 1.8, 0.34, 0, 0))
    strike = (add(both({"Wing1R": (-0.2, 0, -0.30), "Wing2R": (0, 0, -0.25), "Wing3R": (0, 0, -0.20)}), tr_zap(1, 1), {"Head": (-0.05, 0, 0), "Jaw": (0.05, 0, 0), "Flash": (-0.30, 0, 0), "Tail1": (-1.25, 0, 0), "Tail2": (-0.30, 0, 0), "Tail3": (-0.60, 0, 0)}), (0, 2.4, -3.0, -0.26, 0, 0))
    pose, root = keys(t, (0, rest), (0.31, climb, ease_out), (0.40, climb), (0.5, strike, ease_in), (0.74, strike), (1, rest))
    k, w = shake(t, 0.5, 0.86, 7)
    return add(pose, {"Flash": (0, 0, 0.14 * k * w), "Cloud2": (0, 0, 0.16 * k * w), "Tail3": (0.2 * k * w, 0.3 * k * w, 0), "DropL": (0, 0, flick(t, 3, 30, 0.25) * k), "DropR": (0, 0, flick(t, 4, 30, 0.25) * k)}), moved(root, 0, 0, 0, 0, 0, 0.10 * k * w)


TEMPEST_CLIPS = clipset("TempestRayClips", tr_swim, tr_chase, tr_idle, tr_sleep, tr_attack, tr_wake, (2.3, 1.2, 4.2, 4.6, 1.0, 1.4))


# ---------------------------------------------------------------- Volt Jelly: pumps on its cables, never lets the sparks rest
def vj_cables(out, f, b, curl, swing=0.0, plug=0.0):
    """out = splayed sideways, f / b = front pair forwards / back pair backwards, curl = the lower half bends back in"""
    p = {"CableFR": (f, 0, out), "CableBR": (-b, 0, out), "WireFR": (-f * 0.4 - curl * 0.5, 0, -curl), "WireBR": (b * 0.4 + curl * 0.5, 0, -curl), "PlugFR": (plug, 0, plug), "PlugBR": (-plug, 0, plug)}
    p = both(p)
    for k in ("CableFL", "CableFR", "CableBL", "CableBR"):
        p = add(p, {k: (0, 0, swing)})
    return p


def vj_arcs(t, n, amp, seed=0):
    f = lambda k, a: flick(t, seed + k, n, a * amp)
    return {"Core": (0.10 * s(2 * t), 0.5 * s(t), 0.10 * s(2 * t, 1.5)), "Arc1": (f(1, 1.2), f(2, 0.55), f(3, 0.45)), "Arc2": (f(4, 1.2), f(5, 0.55), f(6, 0.45)), "Arc3": (f(7, 0.4), f(8, 0.55), f(9, 1.2)), "Arc4": (f(10, 0.4), f(11, 0.55), f(12, 1.2))}


def vj_ribbons(t, amp, trail=0.0, f=1):
    return {"RibbonA": (trail + amp * s(f * t, -0.6), 0.8 * amp * s(f * t), amp * s(f * t, 0.6)), "RibbonB": (trail + amp * s(f * t, -1.4), 0.8 * amp * s(f * t, 2), amp * s(f * t, -0.6))}


def vj_pump(t):
    """0 = spread .. 1 = squeezed: a quick squeeze, a long glide"""
    t %= 1.0
    return ease_out(t / 0.28) if t < 0.28 else 1 - smooth((t - 0.28) / 0.72)


def vj_swim(t):
    q, late = vj_pump(t), vj_pump(t - 0.10)
    pose = add(vj_cables(0.62 - 0.72 * q, 0.55 - 0.65 * q, 0.55 - 0.45 * q, 0.62 - 0.8 * late, plug=0.35 - 0.5 * late), vj_arcs(t, 14, 1), vj_ribbons(t, 0.18, -0.22))
    return pose, (0, 0.6 + 1.7 * vj_pump(t - 0.14), 0.3 * s(t), -0.16 + 0.06 * s(t, 1), 0.05 * s(t), 0.05 * s(t, 2))


def vj_chase(t):
    q, late = vj_pump(2 * t), vj_pump(2 * t - 0.12)
    pose = add(vj_cables(0.42 - 0.35 * q, 1.35 - 0.55 * q, 0.95 - 0.7 * q, 0.45 - 0.6 * late, plug=0.4 - 0.6 * late), vj_arcs(t, 14, 1.2, 20), vj_ribbons(t, 0.28, -0.7, 2))
    return pose, (0.5 * s(t), 0.9 + 1.2 * vj_pump(2 * t - 0.14), 0, -0.34 + 0.08 * s(2 * t), 0.12 * s(t), 0.12 * s(t, 1.6))


def vj_idle(t):
    k = bump(t, 0.50, 0.72)  # rubs its two front plugs together and grins
    w = math.sin(TAU * 10 * t)
    pose = add(vj_cables(0.34 + 0.08 * s(t), 0.24 + 0.05 * s(t, 1), 0.24, 0.30 + 0.08 * s(t, -0.8), 0.04 * s(t), 0.1), vj_arcs(t, 24, 0.9, 40), vj_ribbons(t, 0.14), both({"CableFR": (0.75 * k + 0.05 * k * w, 0, -0.30 * k), "WireFR": (0.55 * k - 0.12 * k * w, 0, -0.42 * k)}),
               {"Brow": (0, 0, 0.05 * k * w)})
    return pose, (0, 0.9 + 0.35 * s(t, -0.4), 0, 0.03 * s(t, 1), 0.14 * s(t), 0.04 * s(t, 2))


def vj_sleep(t):
    """sits down on its own cables, sparks turned down low"""
    b = s(t)
    pose = add(both({"CableFR": (0.75, 0, 1.24 + 0.02 * b), "CableBR": (-0.75, 0, 1.24 + 0.02 * b), "WireFR": (0, 0, 0.42), "WireBR": (0, 0, 0.42), "PlugFR": (0, 0, 0.05), "PlugBR": (0, 0, 0.05)}),
               {"RibbonA": (1.45, 0, 0.1), "RibbonB": (-1.45, 0, -0.1), "Core": (0, 0.35 * s(t), 0), "Arc1": (0, 0, UP + 0.12 * s(t, 1)), "Arc2": (0, 0, DOWN + 0.12 * s(t, 2)), "Arc3": (DOWN + 0.1 * b, 0, 0), "Arc4": (UP + 0.1 * b, 0, 0)})
    return pose, (0, -5.5 + 0.12 * b, 0, 0, 0, 0.012 * b)


def vj_wake(t):
    a, z = vj_sleep(0), vj_idle(0)
    a = ({k: v for k, v in a[0].items()}, a[1])
    pop = (add(vj_cables(-0.2, -0.1, -0.1, -0.1, plug=-0.2), vj_ribbons(0, 0)), (0, 2.6, 0.4, 0.12, 0, 0))
    rage = (add(vj_cables(1.15, 0.55, 0.55, -0.55, plug=0.5), vj_ribbons(0, 0)), (0, 2.0, -0.6, 0.16, 0, 0))
    pose, root = keys(t, (0, a), (0.18, pop, ease_out), (0.32, pop), (0.48, rage, back_out), (0.82, rage), (1, z))
    k = gate(t, 0.10, 0.98, 0.06)
    pose = add(pose, scale(vj_arcs(t, 40, 1.3, 60), k))
    k, w = shake(t, 0.44, 0.96, 13)
    k = math.sin(math.pi * k)
    return add(pose, both({"CableFR": (0, 0, 0.10 * k * w), "CableBR": (0, 0, -0.10 * k * w), "WireFR": (0, 0, -0.16 * k * w), "WireBR": (0, 0, 0.16 * k * w)})), moved(root, 0, 0.12 * k * w, 0, 0, 0.10 * k * w, 0)


def vj_attack(t):
    """winds up, then stabs with all four plugs at once"""
    rest = (add(vj_cables(0.34, 0.24, 0.24, 0.30), vj_ribbons(0, 0)), (0, 0.9, 0, 0, 0, 0))
    wind = (add(vj_cables(0.95, -0.55, 1.2, -0.7, plug=-0.4), vj_ribbons(0, 0), {"RibbonA": (0.5, 0, 0), "RibbonB": (0.5, 0, 0)}), (0, 2.6, 2.4, 0.36, 0, 0))
    stab = (add(both({"CableFR": (1.62, 0, -0.16), "CableBR": (1.05, 0, 0.32), "WireFR": (0.05, 0, -0.10), "WireBR": (0.45, 0, -0.15)}), {"RibbonA": (-0.9, 0, 0), "RibbonB": (-0.9, 0, 0)}), (0, 0.6, -3.4, -0.30, 0, 0))
    pose, root = keys(t, (0, rest), (0.32, wind, ease_out), (0.41, wind), (0.5, stab, ease_in), (0.78, stab), (1, rest))
    pose = add(pose, vj_arcs(t, 30, 0.8 + 0.7 * bump(t, 0.3, 0.9), 80))
    k, w = shake(t, 0.5, 0.88, 13)
    return add(pose, both({"CableFR": (0.10 * k * w, 0, 0), "WireFR": (-0.18 * k * w, 0, 0), "CableBR": (-0.1 * k * w, 0, 0)})), moved(root, 0, 0, 0, 0, 0.12 * k * w, 0.06 * k * w)


JELLY_CLIPS = clipset("VoltJellyClips", vj_swim, vj_chase, vj_idle, vj_sleep, vj_attack, vj_wake, (1.9, 1.1, 4.0, 4.6, 1.0, 1.4))


# ---------------------------------------------------------------- Cyclone Seahorse: rides a waterspout
def cs_spin(t, turns, lean=0.0, sway=0.0, f=1, fold=0.0, ph=0.0):
    """every ring looks the same after a quarter turn, so it only ever turns -45..45 degrees, over and over.
    turns = quarter turns per loop of the widest ring; the lower ones go faster"""
    out = {}
    for k in range(6):
        q = ((t * (turns + k) + 0.37 * k) % 1 - 0.5) * math.pi / 2
        x = (lean + sway * s(f * t, ph - 0.55 * k)) * (0.35 + 0.22 * k)
        out[f"V{k + 1}"] = (x + (math.pi * fold if k > 3 else 0), q, 0)
    out["Spray"] = (0.35 * lean, ((t * (turns + 2)) % 1 - 0.5) * math.pi / 2, 0.0)
    return out


def cs_fins(t, f=8, pec=0.3, ear=0.75, amp=1.0):
    return add(both({"PecR": (0.2 * s(f * t, 1), 0, pec + 0.34 * amp * s(f * t)), "EarR": (0, ear + 0.10 * amp * s(f / 2 * t), 0)}), {"Dorsal": (0, 0.30 * amp * s(f * t, 0.5), 0)})


def cs_swim(t):
    pose = add(cs_spin(t, 3, -0.16, 0.05), cs_fins(t), {"Neck": (0.06 * s(t, 1), 0.06 * s(t), 0), "Head": (0.16 + 0.05 * s(t, 0.2), 0.05 * s(t, -0.6), 0), "Plume": (0.10 * s(t, -1), 0.12 * s(t, -1.6), 0)})
    return pose, (0.3 * s(t), 0.8 + 0.45 * s(t, 0.6), 0, -0.20 + 0.04 * s(t, 1.4), 0.10 * s(t, 0.5), 0.09 * s(t, 0.2))


def cs_chase(t):
    """tilts at you like a knight with a lance"""
    pose = add(cs_spin(t, 3, -0.55, 0.10, 2), cs_fins(t, 6, 0.1, 0.35), {"Neck": (0.10 + 0.07 * s(2 * t, 1), 0.10 * s(t), 0), "Head": (0.36 + 0.10 * s(2 * t, 0.2), 0, 0), "Plume": (0.30 + 0.12 * s(2 * t, -1), 0.14 * s(2 * t, -1.6), 0)})
    return pose, (0.9 * s(t), 1.0 + 0.4 * s(2 * t, 0.6), 0, -0.56 + 0.07 * s(2 * t, 1.4), 0.12 * s(t, 1.2), 0.24 * s(t, 0.4))


def cs_idle(t):
    k = bump(t, 0.42, 0.66)  # tosses its head and blows through its trumpet
    pose = add(cs_spin(t, 7, 0.0, 0.06), cs_fins(t, 12), {"Neck": (0.03 * s(t, 1) - 0.12 * k, 0.12 * s(t), 0), "Head": (0.05 * s(t, 0.2) + 0.42 * k, 0.16 * s(t, -0.5), 0.05 * s(t)), "Plume": (0.06 * s(t, -1) - 0.25 * k, 0.10 * s(2 * t, -1.6), 0), "Snout": (0.12 * k, 0, 0)}, both({"EarR": (0, 0.35 * k, 0), "PauldronR": (0, 0, 0.10 * k)}))
    return pose, (0, 0.6 + 0.35 * s(t, 0.6), 0, 0.02 * s(t), 0.08 * s(t, 0.5), 0.05 * s(t, 0.2))


def cs_sleep(t):
    """the spout sinks to a lazy whirl and it nods off on top"""
    b = s(t)
    pose = add(cs_spin(t, 3, 0.0, 0.03, fold=1.0), both({"PecR": (0, 0, -0.55 + 0.04 * b), "EarR": (0, 0.30, 0)}), {"Neck": (-0.24 + 0.03 * b, 0.05, 0), "Head": (-0.38 + 0.04 * s(t, -0.4), 0.10, 0.06), "Plume": (-0.30 + 0.05 * s(t, -0.9), 0, 0), "Dorsal": (0, 0.12 * b, 0)})
    return pose, (0, -3.2 + 0.10 * b, 0, 0.02 * b, 0, 0.04 * s(t, 0.7))


def cs_wake(t):
    a, z = cs_sleep(0), cs_idle(0)
    jump = (add(both({"PecR": (0, 0, 0.9), "EarR": (0, 1.2, 0)}), {"Neck": (0.25, 0, 0), "Head": (0.30, 0, 0), "Plume": (-0.3, 0, 0)}), (0, 3.2, 0.4, 0.10, 0, 0))
    rear = (add(both({"PecR": (0, 0, 0.7), "EarR": (0, 1.25, 0), "PauldronR": (0, 0, 0.25)}), {"Neck": (0.20, 0, 0), "Head": (0.62, 0, 0), "Plume": (-0.4, 0, 0), "Snout": (0.15, 0, 0)}), (0, 2.2, 0.8, 0.40, 0, 0))
    strip = lambda p: ({k: v for k, v in p[0].items() if k[0] != "V" and k != "Spray"}, p[1])
    pose, root = keys(t, (0, strip(a)), (0.16, jump, back_out), (0.32, jump), (0.48, rear, back_out), (0.80, rear), (1, strip(z)))
    lean = 0.75 * bump(t, 0.32, 1.0)
    k, w = shake(t, 0.44, 0.95, 10)
    k = math.sin(math.pi * k)
    return add(pose, cs_spin(t, 9, lean, 0.12, 2, fold=1 - gate(t, 0.06, 2, 0.05)), {"Head": (0, 0.14 * k * w, 0.08 * k * w), "Plume": (0, 0.3 * k * w, 0)}), root


def cs_attack(t):
    """leans back, swings the whole waterspout forward, then rams with the armoured head"""
    rest = (both({"PecR": (0, 0, 0.3), "EarR": (0, 0.75, 0)}), (0, 0.7, 0, -0.1, 0, 0))
    back = (add(both({"PecR": (0, 0, 0.8), "EarR": (0, 1.2, 0)}), {"Neck": (0.34, 0, 0), "Head": (0.18, 0, 0), "Plume": (-0.3, 0, 0)}), (0, 2.4, 2.4, 0.62, 0, 0))
    ram = (add(both({"PecR": (0, 0, -0.5), "EarR": (0, 0.25, 0)}), {"Neck": (-0.28, 0, 0), "Head": (0.42, 0, 0), "Plume": (0.6, 0, 0)}), (0, 0.9, -4.4, -0.86, 0, 0))
    pose, root = keys(t, (0, rest), (0.30, back, ease_out), (0.40, back), (0.5, ram, ease_in), (0.70, ram), (1, rest))
    lean = keys(t, (0, ({}, (0, 0, 0, 0, 0, 0))), (0.30, ({}, (-0.5, 0, 0, 0, 0, 0)), ease_out), (0.46, ({}, (0.75, 0, 0, 0, 0, 0))), (0.72, ({}, (0.55, 0, 0, 0, 0, 0))), (1, ({}, (0, 0, 0, 0, 0, 0))))[1][0]
    k, w = shake(t, 0.5, 0.84, 8)
    return add(pose, cs_spin(t, 7, lean, 0), {"Head": (0, 0.14 * k * w, 0.12 * k * w), "Plume": (0.2 * k * w, 0, 0)}), moved(root, 0, 0, 0.5 * k * w, 0, 0, 0.08 * k * w)


# lengths with an odd number of frames that three doesn't divide: boxlib then keeps every frame, which the spin needs
SEAHORSE_CLIPS = clipset("CycloneSeahorseClips", cs_swim, cs_chase, cs_idle, cs_sleep, cs_attack, cs_wake, (61 / 30, 29 / 30, 109 / 30, 121 / 30, 1.0, 1.4))


# ---------------------------------------------------------------- Drake Eel: a cobra that breathes fire
DE_CHAIN = ["S2", "S3", "S4", "S5", "Tail"]
FIRE_OUT = math.pi - 0.42  # forwards and down, so it pours out of the mouth and not off the nose


def de_stance(ear=0.75, horn=0.35, whisk=0.45):
    return both({"HornR": (0, horn, 0), "EarR": (0, ear, 0), "WhiskR": (0, whisk, 0)})


def de_pecs(up, back=0.0, twist=0.0):
    return both({"PecR": (twist, -back, up)})


def de_flow(t, amp, f=1, back=0.0):
    """whiskers and flames trail behind every move"""
    return add(both({"WhiskR": (-back + 0.8 * amp * s(f * t, -0.7), amp * s(f * t, 0.8), 0)}), {"ManeA": (0, amp * s(f * t, -0.8), 0), "ManeB": (0, amp * s(f * t, -1.4), 0), "FlameA": (0, 0, amp * s(f * t, -1.0)), "FlameB": (0, 0, amp * s(f * t, -1.9)), "FlameC": (0, 0, amp * s(f * t, -2.8))})


def de_neck(up, amp=0.0, t=0.0, f=1, look=0.0):
    """up = 1: reared like a cobra, 0: stretched forward; the head stays level"""
    a = 0.42 - 1.0 * (1 - up)
    return {"Neck1": (a + 0.4 * amp * s(f * t, 1.0), 0.5 * amp * s(f * t, 0.4) + look * 0.4, 0), "Neck2": (-0.10 - 0.25 * (1 - up) + 0.5 * amp * s(f * t, 0.2), 0.5 * amp * s(f * t, -0.3) + look * 0.4, 0),
            "Head": (-0.30 + 1.22 * (1 - up) - 0.7 * amp * s(f * t, 0.6), -0.4 * amp * s(f * t) + look * 0.4, 0)}


def de_swim(t, amp=1.0):
    pose = add(de_stance(), de_flow(t, 0.16), de_neck(0.55, 0.16 * amp, t), wave(t, DE_CHAIN, (0.34 * amp, 0.44 * amp, 0.50 * amp, 0.54 * amp, 0.6 * amp), 1.05), wave(t, DE_CHAIN, (0.08, 0.10, 0.11, 0.12, 0.13), 1.05, ph=1.6, axis=0),
               de_pecs(0.1 + 0.35 * s(t, 0.5), 0.3, 0.3 * s(t, 1.8)), {"Jaw": (-0.16 - 0.07 * s(t, -0.5), 0, 0)})
    return pose, (0.35 * amp * s(t, 2.2), 0.8 + 0.25 * s(t, 1.0), 0, 0.05 * s(t, 0.2), 0.24 * amp * s(t, 3.6), 0.10 * amp * s(t, 0.8))


def de_idle(t):
    """reared up and swaying, its throat glowing as it breathes"""
    k = bump(t, 0.48, 0.78)
    pose = add(de_stance(0.75 + 0.35 * k), de_flow(t, 0.13), de_neck(1.0, 0.14, t, look=0.35 * s(t, -0.4)), wave(t, DE_CHAIN, (0.30, 0.36, 0.34, 0.30, 0.4), 1.0), {"S2": (0, 0.35, 0), "S3": (0, 0.45, 0), "S4": (-0.06, 0.30, 0), "S5": (-0.16, -0.2, 0), "Tail": (-0.22, -0.3, 0)},
               de_pecs(0.05 + 0.16 * s(2 * t)), {"Jaw": (-0.12 - 0.42 * k, 0, 0), "Neck1": (0.10 * k, 0, 0), "Head": (0.14 * k, 0, 0.05 * k * math.sin(TAU * 9 * t))})
    return pose, (0.2 * s(t, 1.2), 0.3 + 0.15 * s(t, 0.6), 0, 0.03 * s(t, 1), -0.12 + 0.08 * s(t), 0.04 * s(t))


def de_chase(t):
    g = chomp(2 * t, 0.6)
    pose = add(de_stance(0.30, 0.25, 0.25), de_flow(t, 0.26, 2, 0.35), de_neck(0.12, 0.22, t, 2), wave(t, DE_CHAIN, (0.50, 0.62, 0.68, 0.72, 0.8), 1.15, 2), de_pecs(0.15 + 0.25 * s(2 * t), 0.8),
               {"Jaw": (-0.10 - 0.62 * g, 0, 0), "Head": (0.24 * g, 0, 0)})
    return pose, (0.4 * s(2 * t, 2.2), 1.3 + 0.35 * s(t, 0.3), 0.4 * s(2 * t, 1.4), 0.08 * s(t, 1.7), 0.28 * s(2 * t, 3.6), 0.24 * s(t, 0.4))


def de_sleep(t):
    """coiled up, chin on its own back, a wisp of ember light with every breath"""
    b = s(t)
    pose = add(de_stance(0.15, 0.30, 0.2), {"S2": (0, 0.62, 0), "S3": (0, 0.80, 0), "S4": (0, 0.86, 0), "S5": (0, 0.80, 0), "Tail": (0, 0.55 + 0.05 * s(t, -1), 0.9), "Neck1": (-0.95 + 0.02 * b, 0, 0), "Neck2": (-0.42, 0, 0), "Head": (1.22 + 0.03 * b, 0, 0.10),
                                           "Jaw": (-0.05 - 0.05 * s(t, 0.5), 0, 0), "ManeA": (0, 0.2, 0), "FlameA": (0, 0, 0.2), "FlameB": (0, 0, 0.25)}, de_pecs(-0.2 - 0.04 * b, 0.3), both({"WhiskR": (0.05 * s(t, -0.6), 0, 0)}))
    return pose, (0, -1.0 + 0.06 * b, 0, 0, -0.25, 0)


def de_fire(t, a, b):
    """the flame flips out of the throat between a and b and flickers"""
    k = gate(t, a, b, 0.035)
    return {"Fire": (FIRE_OUT * k + 0.10 * k * math.sin(t * TAU * 14), 0.10 * k * math.sin(t * TAU * 11), 0)}


def de_wake(t):
    a, z = de_sleep(0), de_idle(0)
    jolt = (add(de_stance(1.0), de_neck(1.1), de_pecs(0.7, -0.1), {"Head": (0.25, 0, 0), "Jaw": (-0.12, 0, 0), "S2": (0, 0.2, 0), "S3": (0, 0.4, 0), "S4": (0, 0.7, 0), "S5": (0, 0.8, 0), "Tail": (0, 0.8, 0)}), (0, 1.6, 0.5, 0.12, 0, 0))
    hiss = (add(de_stance(1.25, 0.5, 0.8), de_neck(1.25), de_pecs(0.6, -0.4), {"Head": (0.10, 0, 0), "Jaw": (-0.85, 0, 0), "S2": (0, 0.45, 0), "S3": (0, 0.3, 0), "S4": (-0.1, -0.5, 0), "S5": (-0.15, -0.5, 0), "Tail": (-0.2, -0.4, 0)}), (0, 1.0, -0.4, 0.16, 0, 0))
    pose, root = keys(t, (0, a), (0.15, jolt, back_out), (0.30, jolt), (0.46, hiss, back_out), (0.82, hiss), (1, z))
    k, w = shake(t, 0.42, 0.95, 10)
    k = math.sin(math.pi * k)
    return add(pose, de_fire(t, 0.52, 0.76), {"Head": (0, 0.12 * k * w, 0.05 * k * w), "Neck2": (0, 0.06 * k * w, 0)}, both({"EarR": (0, 0.14 * k * w, 0), "WhiskR": (0.3 * k * w, 0, 0)}), scale(wave(t, DE_CHAIN, (0.1, 0.2, 0.3, 0.4, 0.5), 1.0, 3), k)), root


def de_attack(t):
    rest = de_swim(0, 0.6)
    rear = (add(de_stance(1.2, 0.5, 0.7), de_neck(1.45), de_pecs(0.6, -0.3), {"Head": (0.05, 0, 0), "Jaw": (-0.55, 0, 0), "S2": (0, 0.5, 0), "S3": (0, -0.6, 0), "S4": (0, -0.6, 0), "S5": (0, 0.3, 0), "Tail": (0, 0.5, 0)}), (0, 1.8, 2.6, 0.24, 0, 0))
    strike = (add(de_stance(0.2, 0.2, 0.2), de_neck(0.0), de_pecs(0.0, 0.9), {"Head": (0.10, 0, 0), "Jaw": (-0.80, 0, 0), "S2": (0, 0.05, 0), "S5": (0, -0.1, 0), "Tail": (0, -0.2, 0)}, both({"WhiskR": (-0.6, 0, 0)})), (0, 0.9, -3.0, -0.10, 0, 0))
    pose, root = keys(t, (0, rest), (0.33, rear, ease_out), (0.41, rear), (0.5, strike, ease_in), (0.80, strike), (1, rest))
    k, w = shake(t, 0.5, 0.88, 9)
    return add(pose, de_fire(t, 0.45, 0.80), {"Head": (0, 0.16 * k * w, 0), "Neck1": (0, 0.12 * k * w, 0)}, {n: (0, 0.16 * k * math.sin((t - 0.5) * TAU * 6 - i), 0) for i, n in enumerate(DE_CHAIN)}), root


DRAKEEEL_CLIPS = clipset("DrakeEelClips", de_swim, de_chase, de_idle, de_sleep, de_attack, de_wake, (1.8, 0.95, 4.2, 4.8, 1.1, 1.5))


# ---------------------------------------------------------------- Magma Turtle: a mountain that gallops
def mt_leg(n, sd, swing, lift, out=0.0):
    """swing + = foot forward, lift = knee bent"""
    sg = 1 if sd == "R" else -1
    return {f"Leg{n}{sd}": (swing, 0, sg * out), f"Foot{n}{sd}": (-swing * 0.75 - lift, 0, -sg * out)}


def mt_smoke(t, amp, f=1, back=0.0, ph=0.0):
    """the smoke leans away from where it goes and rolls over itself"""
    return {"Smoke1": (back * 0.7 + amp * s(f * t, ph), 0.3 * amp * s(f * t, ph + 1), amp * s(f * t, ph + 1.4)), "Smoke2": (back + 1.5 * amp * s(f * t, ph - 0.9), 0, 1.5 * amp * s(f * t, ph + 0.5)), "Smoke3": (back + 2.0 * amp * s(f * t, ph - 1.8), 0, 2.0 * amp * s(f * t, ph - 0.4))}


def mt_erupt(t, a, b):
    k = gate(t, a, b, 0.035)
    return {"PlumeA": (math.pi * k, 0, 0.09 * k * math.sin(t * TAU * 13)), "PlumeB": (math.pi * k + 0.09 * k * math.sin(t * TAU * 11), 0, 0), "Smoke1": (1.05 * k, 0, 0.35 * k), "Smoke2": (0.3 * k, 0, 0.3 * k), "Smoke3": (0.3 * k, 0, -0.4 * k)}


def mt_walk(t, f, swing, lift):
    pose = {}
    for n, sd, ph in (("F", "R", 0.0), ("B", "L", 0.35), ("F", "L", math.pi), ("B", "R", math.pi + 0.35)):
        pose = add(pose, mt_leg(n, sd, swing * s(f * t, ph), lift * max(0.0, s(f * t, ph + math.pi / 2)), 0.05))
    return pose


def mt_swim(t):
    """stomp, stomp: the shell rocks and the head nods with each step"""
    pose = add(mt_walk(t, 1, 0.42, 0.30), mt_smoke(t, 0.10, 2, 0.14), {"Neck": (0.06 * s(2 * t, 0.6), 0.07 * s(t, 0.5), 0), "Head": (0.05 + 0.07 * s(2 * t, 0.1), 0.06 * s(t), 0), "Jaw": (-0.08 - 0.06 * s(2 * t), 0, 0), "Tail1": (0.05, 0.28 * s(t), 0), "Tail2": (0, 0.35 * s(t, -0.8), 0)})
    return pose, (0.25 * s(t), 0.15 + 0.28 * abs(s(t, 0.3)), 0, 0.02 * s(2 * t, 1), 0.04 * s(t, 1), 0.075 * s(t, 0.3))


def mt_chase(t):
    """a full gallop, lava slopping"""
    g = chomp(t + 0.1, 0.6)
    a, b = s(t), s(t, -1.3)
    pose = add(mt_leg("F", "L", 0.75 * a, 0.5 * max(0, s(t, 1.2)), 0.1), mt_leg("F", "R", 0.75 * s(t, -0.35), 0.5 * max(0, s(t, 0.9)), 0.1), mt_leg("B", "L", 0.75 * b, 0.5 * max(0, s(t, -0.2)), 0.1), mt_leg("B", "R", 0.75 * s(t, -1.65), 0.5 * max(0, s(t, -0.5)), 0.1),
               mt_smoke(t, 0.20, 1, 0.50), {"Neck": (0.10 + 0.14 * s(t, 2.4), 0, 0), "Head": (0.10 + 0.20 * g, 0, 0), "Jaw": (-0.08 - 0.50 * g, 0, 0), "Tail1": (-0.15 + 0.35 * s(t, 1), 0.1 * s(t), 0), "Tail2": (0.4 * s(t), 0, 0)})
    return pose, (0, 1.0 + 0.95 * s(t, 0.5), 0.3 * s(t), 0.15 * s(t, 2.2), 0, 0.03 * s(t, 1))


def mt_idle(t):
    k = bump(t, 0.55, 0.80)  # a burp from the crater
    pose = add(mt_leg("F", "L", 0.05, 0, 0.08), mt_leg("F", "R", 0.05, 0, 0.08), mt_leg("B", "L", -0.05, 0, 0.08), mt_leg("B", "R", -0.05, 0, 0.08), mt_smoke(t, 0.12), {
        "Neck": (0.04 * s(t) + 0.10 * k, 0.24 * s(t, 0.6), 0), "Head": (0.03 * s(t, -0.4) + 0.12 * k, 0.16 * s(t, 0.1), 0.04 * s(t)), "Jaw": (-0.07 - 0.05 * s(3 * t) - 0.28 * k, 0, 0), "Tail1": (0, 0.20 * s(2 * t), 0), "Tail2": (0, 0.25 * s(2 * t, -0.8), 0)},
               {"Smoke1": (0, 0, 0.12 * k * math.sin(TAU * 9 * t)), "Shell1": (0, 0, 0.010 * k * math.sin(TAU * 9 * t))})
    return pose, (0, 0.05 + 0.12 * s(t, 0.4), 0, 0.015 * s(t) + 0.03 * k, 0, 0.012 * s(t, 1))


def mt_sleep(t):
    """flat on its belly, legs out, chin on the ground: only the smoke moves"""
    b = s(t)
    pose = add(mt_leg("F", "R", 0.95, 0, 1.3), mt_leg("F", "L", 0.95, 0, 1.3), mt_leg("B", "R", -0.6, 0, 1.3), mt_leg("B", "L", -0.6, 0, 1.3), mt_smoke(t, 0.09), {
        "Neck": (-0.05 + 0.02 * b, 0.10, 0), "Head": (0.05 + 0.02 * b, 0.12, 0.05), "Jaw": (-0.02 - 0.03 * s(t, 0.5), 0, 0), "Tail1": (0.12, 0.35, 0), "Tail2": (0.05, 0.4 + 0.04 * b, 0)})
    return pose, (0, -2.2 + 0.09 * b, 0, 0.0, 0, 0)


def mt_wake(t):
    """the mountain wakes: a rumble, then it blows its top"""
    a, z = mt_sleep(0), mt_idle(0)
    up = (add(mt_leg("F", "R", 0.0, 0, 0.12), mt_leg("F", "L", 0.0, 0, 0.12), mt_leg("B", "R", 0.0, 0, 0.12), mt_leg("B", "L", 0.0, 0, 0.12), {"Neck": (0.12, 0, 0), "Head": (0.16, 0, 0), "Jaw": (-0.1, 0, 0)}), (0, 0.9, 0.3, 0.06, 0, 0))
    roar = (add(mt_leg("F", "R", 0.55, 0.1, 0.15), mt_leg("F", "L", 0.55, 0.1, 0.15), mt_leg("B", "R", -0.12, 0, 0.12), mt_leg("B", "L", -0.12, 0, 0.12), {"Neck": (0.28, 0, 0), "Head": (0.22, 0, 0), "Jaw": (-0.75, 0, 0), "Tail1": (-0.3, 0, 0)}), (0, 1.2, 0.6, 0.22, 0, 0))
    pose, root = keys(t, (0, a), (0.16, up, back_out), (0.34, up), (0.48, roar, back_out), (0.80, roar), (1, z))
    k, w = shake(t, 0.06, 0.95, 13)
    k = math.sin(math.pi * k)
    return add(pose, mt_erupt(t, 0.40, 0.84), {"Shell1": (0, 0, 0.025 * k * w), "Shell2": (0, 0, -0.025 * k * w), "Shell3": (0, 0, 0.03 * k * w), "Head": (0, 0.07 * k * w, 0.03 * k * w)}), root


def mt_attack(t):
    """rears up on its hind legs and comes down with everything, crater first"""
    rest = mt_idle(0)
    rear = (add(mt_leg("F", "R", 1.0, 0.5, 0.2), mt_leg("F", "L", 1.0, 0.5, 0.2), mt_leg("B", "R", -0.42, 0, 0.12), mt_leg("B", "L", -0.42, 0, 0.12), {"Neck": (0.20, 0, 0), "Head": (0.18, 0, 0), "Jaw": (-0.75, 0, 0), "Tail1": (0.35, 0, 0)}), (0, 2.6, 2.4, 0.46, 0, 0))
    slam = (add(mt_leg("F", "R", 0.45, 0, 0.35), mt_leg("F", "L", 0.45, 0, 0.35), mt_leg("B", "R", -0.35, 0, 0.15), mt_leg("B", "L", -0.35, 0, 0.15), {"Neck": (-0.16, 0, 0), "Head": (0.02, 0, 0), "Jaw": (0.05, 0, 0), "Tail1": (-0.45, 0, 0), "Tail2": (-0.3, 0, 0)}), (0, -0.2, -3.0, -0.10, 0, 0))
    pose, root = keys(t, (0, rest), (0.32, rear, ease_out), (0.42, rear), (0.5, slam, ease_in), (0.78, slam), (1, rest))
    k, w = shake(t, 0.5, 0.86, 9)
    return add(pose, mt_erupt(t, 0.48, 0.86), {"Shell1": (0, 0, 0.03 * k * w), "Shell2": (0, 0, -0.03 * k * w), "Shell3": (0, 0, 0.04 * k * w), "Neck": (0, 0.16 * k * w, 0)}), moved(root, 0, 0.25 * k * abs(w), 0, 0, 0, 0.03 * k * w)


TURTLE_CLIPS = clipset("MagmaTurtleClips", mt_swim, mt_chase, mt_idle, mt_sleep, mt_attack, mt_wake, (1.9, 0.8, 4.2, 5.0, 1.1, 1.6))


# ---------------------------------------------------------------- Dragon Crab: scuttles about under a skull that seems to be alive
def dc_legs(t, beats, swing=0.32, lift=0.34, out=0.26, low=0.0):
    p = {}
    for k in range(3):
        for sd, sg, q in (("L", -1, 0.0), ("R", 1, math.pi)):
            ph = q + k * 2.1
            up = lift * max(0.0, s(beats * t, ph + math.pi / 2))
            p[f"Leg{k + 1}{sd}"] = (0, sg * ((0.32, 0.0, -0.36)[k]) + swing * s(beats * t, ph) * sg, sg * (out + up + low))
            p[f"Shin{k + 1}{sd}"] = (0, 0, sg * (-out * 0.6 - up * 0.5 - low * 1.15))
    return p


def dc_claws(raise_=0.0, spread=0.0, gape=0.4, bend=0.0, side="LR"):
    """raise_ = arms up, spread = outwards, gape = pincers open, bend = the palm tips up"""
    p = {}
    for sd in side:
        sg = 1 if sd == "R" else -1
        p["Arm" + sd] = (raise_ * 0.55, -sg * spread, sg * raise_ * 0.55)
        p["Palm" + sd] = (raise_ * 0.45 + bend, sg * 0.05, -sg * raise_ * 0.25)
        p["Pinch" + sd] = (gape * 0.62, 0, 0)
        p["Thumb" + sd] = (-gape * 0.48, 0, 0)
    return p


DC_STANCE = both({"HornR": (0, 0.30, 0.25), "SpikeR": (0, 0.7, 0)})


def dc_skull(tip=0.0, yaw=0.0, roll=0.0):
    return {"Skull": (0.10 + tip, yaw, roll)}


def dc_eyes(x, z=0.0):
    return both({"EyeR": (x, 0, -z)})


def dc_swim(t):
    pose = add(DC_STANCE, dc_legs(t, 2), dc_claws(0.22 + 0.06 * s(2 * t), 0.05, 0.35 + 0.15 * s(t)), dc_skull(0.03 * s(4 * t, 0.6), 0.04 * s(2 * t), 0.05 * s(2 * t, 0.7)), dc_eyes(0.05 * s(2 * t), 0.06 * s(2 * t, 1)))
    return pose, (0.45 * s(t), 0.15 + 0.16 * abs(s(2 * t)), 0, 0.02 * s(2 * t), 0.10 * s(t, 1), 0.045 * s(2 * t, 0.3))


def dc_chase(t):
    """claws first, clacking left and right, the skull bouncing on its back"""
    gl, gr = chomp(2 * t, 0.55), chomp(2 * t + 0.5, 0.55)
    pose = add(DC_STANCE, dc_legs(t, 3, 0.46, 0.44), dc_claws(0.75 + 0.18 * s(2 * t), 0.10, 0.1 + 1.0 * gl, side="L"), dc_claws(0.75 - 0.18 * s(2 * t), 0.10, 0.1 + 1.0 * gr, side="R"), dc_skull(0.10 + 0.08 * s(3 * t, 0.6), 0.07 * s(2 * t), 0.08 * s(3 * t)), dc_eyes(0.22 + 0.08 * s(3 * t)))
    return pose, (0.9 * s(t), 0.5 + 0.3 * abs(s(3 * t)), 0, 0.05, 0.20 * s(t, 0.8), 0.08 * s(3 * t, 0.3))


def dc_idle(t):
    k = bump(t, 0.50, 0.76)  # lifts the skull like a hat and peeks out from under it
    c = max(0.0, s(4 * t)) * (1 - gate(t, 0.42, 0.8, 0.05))
    pose = add(DC_STANCE, dc_legs(t, 1, 0.05, 0.05), dc_claws(0.20 + 0.06 * s(t), 0.04, 0.20 + 0.55 * c, side="L"), dc_claws(0.26 + 0.06 * s(t, 1) + 0.25 * k, 0.04, 0.25 + 0.4 * k, side="R"), dc_skull(0.02 * s(t) + 0.20 * k, 0.03 * s(t, 1), 0.0), dc_eyes(0.05 * s(t) + 0.24 * k, 0.05 * s(2 * t)))
    return pose, (0, 0.05 + 0.10 * s(t, 0.5) + 0.25 * k, 0, 0.02 * s(t) - 0.03 * k, 0.05 * s(t), 0.02 * s(t, 1))


def dc_sleep(t):
    """pulls its legs in and the skull down over its face: just an old skull in the sand"""
    b = s(t)
    pose = add(DC_STANCE, dc_legs(0.125, 1, 0.0, 0.0, 0.26, 0.50), {f"Leg{k}{sd}": (0, (1 if sd == "R" else -1) * (-0.25, 0, 0.25)[k - 1], 0) for k in (1, 2, 3) for sd in "LR"}, dc_claws(-0.05, -0.32, 0.12, 0.05), dc_skull(-0.17 + 0.025 * b, 0, 0.03), dc_eyes(-0.30 + 0.02 * b))
    return pose, (0, -1.9 + 0.07 * b, 0, 0, 0, 0)


def dc_wake(t):
    """first the dragon seems to wake, then the crab under it"""
    a, z = dc_sleep(0), dc_idle(0)
    lift = (add(DC_STANCE, dc_legs(0, 1, 0, 0), dc_claws(0.0, 0.0, 0.1), dc_skull(0.55), dc_eyes(0.30)), (0, 0.3, 0.3, 0.05, 0, 0))
    hop = (add(DC_STANCE, dc_legs(0, 1, 0, 0, 0.5), dc_claws(1.15, 0.25, 1.1), dc_skull(0.36), dc_eyes(0.35, -0.2)), (0, 2.2, -0.2, 0.14, 0, 0))
    menace = (add(DC_STANCE, dc_legs(0, 1, 0, 0, 0.2), dc_claws(1.05, 0.35, 1.1), dc_skull(0.30), dc_eyes(0.30, -0.1)), (0, 0.5, -0.6, 0.12, 0, 0))
    pose, root = keys(t, (0, a), (0.20, lift, back_out), (0.32, lift), (0.42, hop, ease_out), (0.54, menace, ease_in), (0.84, menace), (1, z))
    k, w = shake(t, 0.50, 0.96, 9)
    k = math.sin(math.pi * k)
    return add(pose, dc_skull(-0.10 + 0.06 * k * w, 0, 0.06 * k * w), {"PinchL": (-0.3 * k * (1 + w) / 2, 0, 0), "PinchR": (-0.3 * k * (1 - w) / 2, 0, 0), "ThumbL": (0.24 * k * (1 + w) / 2, 0, 0), "ThumbR": (0.24 * k * (1 - w) / 2, 0, 0)}), root


def dc_attack(t):
    """both claws high, then they slam shut together while the skull bites down over them"""
    rest = dc_idle(0)
    high = (add(DC_STANCE, dc_legs(0, 1, 0, 0, 0.1), dc_claws(1.35, 0.35, 1.25, 0.25), dc_skull(0.50), dc_eyes(0.4)), (0, 1.4, 2.2, 0.28, 0, 0))
    slam = (add(DC_STANCE, dc_legs(0, 1, 0, 0, 0.42), dc_claws(-0.10, -0.52, 0.0, -0.05), dc_skull(-0.28), dc_eyes(-0.2)), (0, 0.4, -3.8, -0.16, 0, 0))
    pose, root = keys(t, (0, rest), (0.32, high, ease_out), (0.42, high), (0.5, slam, ease_in), (0.76, slam), (1, rest))
    k, w = shake(t, 0.5, 0.86, 8)
    return add(pose, dc_skull(0.06 * k * w - 0.10, 0, 0.09 * k * w), both({"ArmR": (0, 0.06 * k * w, 0)})), moved(root, 0, 0, 0, 0, 0.12 * k * w, 0.05 * k * w)


CRAB_CLIPS = clipset("DragonCrabClips", dc_swim, dc_chase, dc_idle, dc_sleep, dc_attack, dc_wake, (1.6, 1.0, 4.0, 4.6, 1.0, 1.5))


# ---------------------------------------------------------------- Treasure Mimic: an innocent chest, until it isn't
def tm_legs(t, beats, swing, lift, splay=0.5, ph0=0.0):
    p = {}
    for n, sd, ph in (("F", "R", 0.0), ("B", "L", 0.4), ("F", "L", math.pi), ("B", "R", math.pi + 0.4)):
        sg, fb = (1 if sd == "R" else -1), (1 if n == "F" else -1)
        up = lift * max(0.0, s(beats * t, ph + ph0 + math.pi / 2))
        sw = swing * s(beats * t, ph + ph0)
        p[f"Leg{n}{sd}"] = (0.24 * fb + sw, 0, sg * (splay + 0.5 * up))
        p[f"Toe{n}{sd}"] = (-0.24 * fb - sw * 0.5 - up, 0, -sg * (splay * 0.6 + 0.3 * up))
    return p


def tm_arms(t, out=0.9, curl=0.8, fwd=0.2, amp=0.2, f=1, reach=0.0):
    """out = away from the chest, curl = the tips hook back in, reach = both arms pointing ahead"""
    p = {}
    for sd, sg, ph in (("L", -1, 0.0), ("R", 1, 1.4)):
        a = lambda k: amp * s(f * t, ph - 0.8 * k)
        p["Arm1" + sd] = (-fwd - 1.05 * reach + 0.6 * a(0), 0, -sg * (out + a(0.5)))
        p["Arm2" + sd] = (-fwd - 0.25 * reach + a(1), 0, sg * (curl + 1.2 * a(1.4)))
        p["Arm3" + sd] = (-fwd * 0.7 + 0.35 * reach + 1.4 * a(2), 0, sg * (curl * 1.1 + 1.6 * a(2.2)))
    return p


def tm_tongue(t, droop=0.6, amp=0.15, f=1, side=0.0):
    a = lambda k: amp * s(f * t, -0.9 * k)
    b = lambda k: side + amp * 1.4 * s(f * t, 1.0 - 0.9 * k)
    return {"Tongue1": (0.10 + 0.4 * a(0), 0.5 * b(0), 0), "Tongue2": (-droop + a(1), b(1), 0), "Tongue3": (-droop * 0.7 + 1.4 * a(2), 1.3 * b(2), 0)}


def tm_top(lid, crown=0.0, lock=0.0):
    return {"Lid": (lid, 0, 0), "Crown": (0, 0, -0.14 + crown), "Lock": (-0.6 * lid + lock, 0, 0)}


def tm_swim(t):
    pose = add(tm_legs(t, 1, 0.35, 0.45), tm_arms(t), tm_tongue(t, 0.75, 0.16, 2), tm_top(0.62 + 0.10 * s(2 * t, -0.5), 0.10 * s(2 * t), 0.15 * s(2 * t, -1)), {"EyeL": (0, 0.10 * s(t), 0), "EyeR": (0, 0.10 * s(t), 0)})
    return pose, (0.3 * s(t), 1.5 + 0.35 * abs(s(t, 0.3)), 0, 0.03 * s(2 * t, 1), 0.07 * s(t, 1), 0.09 * s(t, 0.3))


def tm_chase(t):
    """gallops after you with its lid clapping and its arms out"""
    g = chomp(2 * t, 0.58)
    pose = add(tm_legs(t, 2, 0.62, 0.7, 0.45), tm_arms(t, 0.55, 0.35, 0.1, 0.3, 2, reach=0.9), tm_tongue(t, 0.1, 0.35, 2), tm_top(0.12 + 0.85 * g, 0.2 * s(2 * t), 0.3 * s(2 * t, -1)))
    return pose, (0.5 * s(t), 1.9 + 0.6 * abs(s(2 * t, 0.3)), 0, -0.10 + 0.10 * s(2 * t, 1), 0.10 * s(t), 0.12 * s(t, 0.6))


def tm_idle(t):
    k = bump(t, 0.46, 0.74)  # licks its lip from one side to the other
    pose = add(tm_legs(t, 1, 0.04, 0.0), tm_arms(t, 0.85 + 0.1 * s(t), 0.75, 0.2, 0.16), tm_tongue(t, 0.85 - 0.75 * k, 0.08, 1, 0.55 * k * s(3 * t)), tm_top(0.66 + 0.05 * s(t) + 0.10 * k, 0.05 * s(t), 0.05 * s(2 * t)), {"EyeL": (0, 0.2 * s(t, 1), 0), "EyeR": (0, 0.2 * s(t, 1), 0)})
    return pose, (0, 1.6 + 0.16 * s(t, 0.5), 0, 0.02 * s(t), 0.05 * s(t, 1), 0.03 * s(t, 0.2))


def tm_packed():
    """everything folded away inside the closed chest"""
    return add(both({"LegFR": (math.pi, 0, 0), "ToeFR": (-2.9, 0, 0), "LegBR": (-math.pi, 0, 0), "ToeBR": (2.9, 0, 0), "Arm1R": (0.12, 0, 1.57), "Arm2R": (2.7, 0, 0), "Arm3R": (-2.8, 0, 0)}))


def tm_sleep(t):
    """a perfectly ordinary treasure chest. That snores, with its tongue out"""
    b = 0.5 + 0.5 * s(t)
    return add(tm_packed(), {"Lid": (0.035 + 0.10 * b, 0, 0), "Crown": (0, 0, -0.14), "Lock": (-0.05 * b, 0, 0), "Tongue1": (0.02, -0.30, 0), "Tongue2": (-1.42 + 0.04 * b, 0, 0.0), "Tongue3": (-0.06 + 0.10 * s(t, -0.6), 0, 0.04)}), (0, -3.38, 0, 0, 0, 0.0)


def tm_wake(t):
    """rattles, goes quiet, and explodes open"""
    a, z = tm_sleep(0), tm_idle(0)
    shut = (add(tm_packed(), tm_top(0.0), {"Tongue1": (0.02, -0.30, 0), "Tongue2": (-1.42, 0, 0)}), (0, -3.38, 0, 0, 0, 0))
    burst = (add(tm_legs(0.125, 1, 0, 0, 0.2), tm_arms(0, 0.35, -0.2, 0.0, 0), tm_tongue(0, -0.35, 0), tm_top(1.25, -0.2, -0.3)), (0, 3.6, 0.2, 0.05, 0, 0))
    roar = (add(tm_legs(0.125, 1, 0, 0, 0.75), tm_arms(0, 1.15, 0.35, 0.15, 0), tm_tongue(0, 0.15, 0), tm_top(1.0, 0.1)), (0, 1.1, -0.4, 0.10, 0, 0))
    pose, root = keys(t, (0, a), (0.10, shut), (0.34, shut), (0.46, burst, ease_out), (0.60, roar, ease_in), (0.84, roar), (1, z))
    k = gate(t, 0.08, 0.32, 0.03)
    w = math.sin(t * TAU * 16)
    root = moved(root, 0.18 * k * w, 0.25 * k * abs(w), 0, 0, 0.05 * k * w, 0.06 * k * math.sin(t * TAU * 11))
    k, w = shake(t, 0.56, 0.97, 9)
    k = math.sin(math.pi * k)
    return add(pose, {"Lid": (0.10 * k * w, 0, 0), "Tongue2": (0.2 * k * w, 0.5 * k * w, 0), "Tongue3": (0.3 * k * w, 0.7 * k * w, 0), "Crown": (0, 0, 0.2 * k * w)}, both({"Arm2R": (0, 0, 0.2 * k * w), "Arm3R": (0, 0, 0.4 * k * w)})), root


def tm_attack(t):
    """lid right back, then CLAP"""
    rest = tm_idle(0)
    wide = (add(tm_legs(0.125, 1, 0, 0, 0.7), tm_arms(0, 1.1, 0.5, 0.2, 0), tm_tongue(0, -0.4, 0), tm_top(1.45, 0.2, -0.3)), (0, 1.8, 2.6, 0.34, 0, 0))
    clap = (add(tm_legs(0.125, 1, 0, 0, 0.35), tm_arms(0, 0.10, 0.45, 0.1, 0, reach=1.15), tm_tongue(0, -0.1, 0), tm_top(0.02, -0.2, 0.3)), (0, 2.0, -4.2, -0.20, 0, 0))
    lick = (add(tm_legs(0.125, 1, 0, 0, 0.5), tm_arms(0, 0.8, 0.8, 0.2, 0), tm_tongue(0, -0.5, 0), tm_top(0.32)), (0, 1.5, -2.6, 0.04, 0, 0))
    pose, root = keys(t, (0, rest), (0.32, wide, ease_out), (0.42, wide), (0.5, clap, ease_in), (0.70, clap), (0.82, lick), (1, rest))
    k, w = shake(t, 0.5, 0.80, 8)
    return add(pose, {"Tongue2": (0, 0.6 * k * w, 0), "Tongue3": (0, 0.8 * k * w, 0), "Crown": (0, 0, 0.3 * k * w)}), moved(root, 0, 0.3 * k * abs(w), 0, 0, 0.14 * k * w, 0.12 * k * w)


MIMIC_CLIPS = clipset("TreasureMimicClips", tm_swim, tm_chase, tm_idle, tm_sleep, tm_attack, tm_wake, (1.5, 0.9, 4.2, 4.4, 1.0, 1.6))


# ---------------------------------------------------------------- Sea Drake: flies under water
SD_CHAIN = ["T1", "T2", "T3", "Fluke"]


def sd_stance(ear=0.8, horn=0.35, tuck=1.0):
    return both({"HornR": (0, horn, 0), "EarR": (0, ear, 0), "PawR": (-0.75 * tuck, 0, 0.10), "FootR": (-0.95 * tuck, 0, 0.10)})


def sd_wings(t, amps, bias=(0.14, 0.05, -0.05), lag=0.85, twist=0.16, f=1, ph=0.0, back=0.0):
    p = {}
    for k in range(3):
        p[f"Wing{k + 1}R"] = (twist * s(f * t, ph + 1.3) * (k == 0), -back * (1.0, 0.4, 0.3)[k], bias[k] + amps[k] * s(f * t, ph - lag * k))
    return both(p)


def sd_neck(a, b, h, look=0.0):
    return {"Neck1": (a, look * 0.4, 0), "Neck2": (b, look * 0.4, 0), "Head": (h, look * 0.5, 0)}


def sd_swim(t):
    pose = add(sd_stance(), sd_wings(t, (0.42, 0.34, 0.44)), sd_neck(-0.10 + 0.07 * s(t, 2.2), -0.25 + 0.06 * s(t, 1.8), 0.28 - 0.10 * s(t, 2.0), 0.10 * s(t)), wave(t, SD_CHAIN, (0.10, 0.14, 0.18, 0.26), 0.8, ph=2.4, axis=0), wave(t, SD_CHAIN, (0.08, 0.12, 0.16, 0.10), 0.9), {"Jaw": (-0.10 - 0.05 * s(t), 0, 0)})
    return pose, (0, 1.6 - 0.75 * s(t, -0.35), 0, 0.04 + 0.06 * s(t, 1.2), 0, 0.05 * s(t, 0.4))


def sd_chase(t):
    g = chomp(2 * t, 0.6)
    pose = add(sd_stance(0.30, 0.2, 1.3), sd_wings(t, (0.62, 0.46, 0.56), (0.12, 0.02, -0.05), 0.9, 0.30, 2, back=0.22), sd_neck(-0.42 + 0.08 * s(2 * t, 2.2), -0.42 + 0.08 * s(2 * t, 1.8), 0.72 - 0.12 * s(2 * t, 2.0) + 0.16 * g, 0.12 * s(t)), wave(t, SD_CHAIN, (0.12, 0.18, 0.24, 0.34), 0.9, 2, ph=2.4, axis=0), wave(t, SD_CHAIN, (0.14, 0.20, 0.24, 0.1), 0.9),
               {"Jaw": (-0.10 - 0.55 * g, 0, 0)})
    return pose, (0.5 * s(t), 1.9 - 0.75 * s(2 * t, -0.35), 0, -0.05 + 0.08 * s(2 * t, 1.2), 0.08 * s(t), 0.26 * s(t, 0.5))


def sd_idle(t):
    """hovers, tilts its head like a puppy, puffs a little flame"""
    k = bump(t, 0.44, 0.70)
    pose = add(sd_stance(0.8 + 0.2 * k, 0.35, 0.6), sd_wings(t, (0.26, 0.22, 0.30), (0.22, 0.06, -0.06), 0.85, 0.08, 2), sd_neck(0.16 + 0.05 * s(t), 0.08, -0.22 + 0.05 * s(t, 1), 0.5 * s(t, 0.4) * (1 - k)), wave(t, SD_CHAIN, (0.14, 0.22, 0.28, 0.2), 0.9), {"T1": (0.12, 0, 0), "T2": (-0.06, 0, 0), "T3": (-0.14, 0, 0), "Head": (0.10 * k, 0, 0.32 * k), "Jaw": (-0.10 - 0.04 * s(t), 0, 0)})
    return pose, (0, 1.2 - 0.35 * s(2 * t, -0.35), 0, 0.14 + 0.02 * s(t), 0, 0.03 * s(t))


def sd_sleep(t):
    """curled up like a cat under its own wings"""
    b = s(t)
    pose = add(both({"HornR": (0, 0.35, 0), "EarR": (0, 0.25, 0), "PawR": (-1.25, 0, 0.2), "FootR": (-1.35, 0, 0.2)}), both({"Wing1R": (0.05, -0.95, -0.15 + 0.02 * b), "Wing2R": (0, -0.35, -0.12), "Wing3R": (0, -0.20, -0.28 + 0.03 * s(t, -0.8))}),
               {"Jaw": (-0.02 - 0.04 * s(t, 0.5), 0, 0), "T1": (0, -0.62, 0), "T2": (0, -0.85, 0), "T3": (0, -0.85, 0), "Fluke": (0, -0.6 + 0.05 * s(t, -1), 0.25)}, level(("Neck1", 0.60, -0.66 + 0.02 * b), ("Neck2", 1.15, -0.80), ("Head", 1.75, -0.04 + 0.03 * b, 0.10)))
    return pose, (0, -2.95 + 0.09 * b, 0, 0, 0, 0)


def sd_fire(t, a, b):
    k = gate(t, a, b, 0.035)
    return {"Fire": (FIRE_OUT * k + 0.10 * k * math.sin(t * TAU * 14), 0.10 * k * math.sin(t * TAU * 11), 0)}


def sd_wake(t):
    a, z = sd_sleep(0), sd_idle(0)
    leap = (add(sd_stance(1.0, 0.35, 0.2), sd_wings(0, (0, 0, 0), (-0.45, -0.35, -0.3)), sd_neck(0.20, 0.10, 0.1), {"Jaw": (-0.1, 0, 0), "T1": (0.2, 0, 0), "T2": (0.2, 0, 0), "T3": (0.2, 0, 0)}), (0, 3.4, 0.4, 0.10, 0, 0))
    roar = (add(sd_stance(1.2, 0.5, 0.0), sd_wings(0, (0, 0, 0), (0.62, 0.30, 0.22), back=-0.12), sd_neck(0.28, 0.12, 0.05), {"Jaw": (-0.80, 0, 0), "T1": (0.15, 0, 0), "T2": (-0.1, 0, 0), "T3": (-0.2, 0, 0)}), (0, 3.0, -0.5, 0.30, 0, 0))
    pose, root = keys(t, (0, a), (0.20, leap, ease_out), (0.32, leap), (0.48, roar, back_out), (0.82, roar), (1, z))
    k, w = shake(t, 0.44, 0.96, 9)
    k = math.sin(math.pi * k)
    return add(pose, sd_fire(t, 0.54, 0.78), {"Head": (0, 0.12 * k * w, 0), "T3": (0, 0.3 * k * w, 0)}, both({"Wing2R": (0, 0, 0.07 * k * w), "Wing3R": (0, 0, 0.14 * k * math.sin((t - 0.44) * TAU * 9 - 1)), "EarR": (0, 0.12 * k * w, 0)})), root


def sd_attack(t):
    rest = (sd_swim(0)[0], (0, 1.6, 0, 0.04, 0, 0))
    rest[0].pop("Fire", None)
    climb = (add(sd_stance(1.1, 0.5, 0.2), sd_wings(0, (0, 0, 0), (0.70, 0.34, 0.26), back=-0.10), sd_neck(0.34, 0.20, -0.28), {"Jaw": (-0.45, 0, 0), "T1": (0, 0, 0), "T2": (0.05, 0, 0), "T3": (0.15, 0, 0), "Fluke": (0.2, 0, 0)}), (0, 4.6, 2.4, 0.42, 0, 0))
    swoop = (add(sd_stance(0.2, 0.2, -0.3), sd_wings(0, (0, 0, 0), (-0.18, -0.10, -0.15), back=0.55), sd_neck(-0.42, -0.42, 0.82), {"Jaw": (-0.75, 0, 0), "T1": (-0.15, 0, 0), "T2": (-0.2, 0, 0), "T3": (-0.2, 0, 0)}), (0, 2.0, -3.6, -0.16, 0, 0))
    pose, root = keys(t, (0, rest), (0.32, climb, ease_out), (0.41, climb), (0.5, swoop, ease_in), (0.80, swoop), (1, rest))
    k, w = shake(t, 0.5, 0.88, 8)
    return add(pose, sd_fire(t, 0.45, 0.80), {"Head": (0, 0.20 * k * w, 0), "Neck2": (0, 0.12 * k * w, 0), "T2": (0, -0.2 * k * w, 0), "T3": (0, -0.3 * k * w, 0)}), root


SEADRAKE_CLIPS = clipset("SeaDrakeClips", sd_swim, sd_chase, sd_idle, sd_sleep, sd_attack, sd_wake, (1.7, 0.95, 4.0, 4.8, 1.1, 1.5))


# ---------------------------------------------------------------- Elder Sea Dragon: slow, enormous, certain
ED_HUMP = {"S2": (-0.34, 0, 0), "S3": (0.10, 0, 0), "S4": (0.42, 0, 0), "S5": (0.26, 0, 0), "S6": (-0.36, 0, 0), "Tail": (-0.42, 0, 0)}  # rises, dives, tail up
ED_CHAIN = ["S2", "S3", "S4", "S5", "S6", "Tail"]


def ed_stance(ear=0.95, whisk=0.55, antler=0.5):
    return both({"AntlerR": (0, antler, -0.08), "EarR": (0, ear, 0), "WhiskR": (0, whisk, 0)})


def ed_neck(up, look=0.0, nod=0.0):
    """up = 1: towers over you; 0: stretched out in front. The head stays level"""
    a, b = 0.30 - 1.05 * (1 - up), -0.26 - 0.22 * (1 - up)
    return {"Neck1": (a, look * 0.35, 0), "Neck2": (b, look * 0.35, 0), "Head": (-a - b - 0.06 + nod, look * 0.45, 0)}


def ed_flow(t, amp, f=1, back=0.0):
    """mane, beard and whiskers answer every move a little later"""
    return add(both({"WhiskR": (-back + 0.8 * amp * s(f * t, -0.8), 0.7 * amp * s(f * t, 0.6), 0), "EarR": (0, 0.5 * amp * s(f * t, -0.4), 0)}),
               {"ManeA": (0.4 * amp * s(f * t, -1.2), 1.1 * amp * s(f * t, -0.8), 0), "ManeB": (0.4 * amp * s(f * t, -1.8), 1.3 * amp * s(f * t, -1.5), 0), "Beard": (back * 0.8 + 0.8 * amp * s(f * t, -1.2), 0, 1.1 * amp * s(f * t, -0.6))})


def ed_fins(up, back=0.0, twist=0.0):
    return both({"FinR": (twist, -back, up)})


def ed_coil(k=1.0):
    """the lower body lies in a ring, the tail fan stands up beside it"""
    return {"S2": (0, 0.55 * k, 0), "S3": (0, 0.78 * k, 0), "S4": (0, 0.80 * k, 0), "S5": (-0.04 * k, 0.62 * k, 0), "S6": (-0.22 * k, 0.10 * k, 0), "Tail": (-0.30 * k, -0.25 * k, 0)}


def ed_swim(t):
    pose = add(ed_stance(), ed_flow(t, 0.16), ed_neck(0.42 + 0.06 * s(t, 1), 0.20 * s(t, 0.6), -0.03 * s(t, 0.4)), wave(t, ED_CHAIN, (0.24, 0.32, 0.38, 0.42, 0.44, 0.5), 0.95), wave(t, ED_CHAIN, (0.12, 0.18, 0.22, 0.22, 0.22, 0.2), 0.95, ph=1.6, axis=0), ED_HUMP,
               ed_fins(-0.05 + 0.34 * s(t, 0.5), 0.15, 0.25 * s(t, 1.8)), {"Jaw": (-0.18 - 0.06 * s(t, -0.5), 0, 0)})
    return pose, (0.5 * s(t, 2.2), 1.8 + 0.5 * s(t, 1.0), 0, 0.05 * s(t, 0.2), 0.16 * s(t, 3.6), 0.07 * s(t, 0.8))


def ed_idle(t):
    """towers over its coils, looks slowly from side to side, then rumbles"""
    k = bump(t, 0.52, 0.80)
    w = math.sin(TAU * 11 * t)
    pose = add(ed_stance(0.95 + 0.18 * k), ed_flow(t, 0.12), ed_neck(1.0 + 0.04 * s(t), 0.42 * s(t, -0.3) * (1 - 0.7 * k), 0.03 * s(t, 1) + 0.10 * k), ed_coil(), wave(t, ED_CHAIN, (0.02, 0.04, 0.06, 0.08, 0.10, 0.16), 0.8), ed_fins(-0.24 + 0.08 * s(t, 0.5) + 0.2 * k, 0.05, 0.05 * s(t, 1)),
               {"Jaw": (-0.14 - 0.05 * s(t) - 0.42 * k, 0, 0), "Head": (0, 0, 0.025 * k * w), "Beard": (0, 0, 0.12 * k * w)})
    return pose, (0, -1.2 + 0.18 * s(t, 0.6), 0, 0.02 * s(t), -0.10 + 0.05 * s(t, 0.4), 0.02 * s(t, 1))


def ed_chase(t):
    """the whole length of it thrown after you, jaws wide"""
    g = chomp(2 * t, 0.62)
    pose = add(ed_stance(0.35, 0.25, 0.42), ed_flow(t, 0.26, 2, 0.35), ed_neck(0.10 + 0.08 * s(2 * t, 1), 0.26 * s(2 * t, 0.6), 0.22 * g), wave(t, ED_CHAIN, (0.32, 0.42, 0.48, 0.52, 0.56, 0.7), 1.05, 2), wave(t, ED_CHAIN, (0.14, 0.18, 0.2, 0.2, 0.2, 0.2), 1.05, 2, ph=1.6, axis=0), scale(ED_HUMP, 0.7), ed_fins(0.05 + 0.40 * s(2 * t, 0.5), 0.55, 0.3 * s(2 * t, 1.8)), {"Jaw": (-0.12 - 0.58 * g, 0, 0)})
    return pose, (0.7 * s(2 * t, 2.2), 2.4 + 0.5 * s(t), 0.5 * s(2 * t, 1.4), 0.03 + 0.05 * s(t, 1.7), 0.20 * s(2 * t, 3.6), 0.18 * s(t, 0.4))


def ed_sleep(t):
    """wound round itself, chin on its tail, the pearl in its chest rising and falling"""
    b = s(t)
    pose = add(ed_stance(0.30, 0.25, 0.5), {"S2": (0, 0.70, 0), "S3": (0, 0.86, 0), "S4": (0, 0.92, 0), "S5": (0, 0.92, 0), "S6": (0, 0.85, 0), "Tail": (0.0, 0.62 + 0.03 * s(t, -1), 1.05), "Jaw": (-0.03 - 0.03 * s(t, 0.5), 0, 0), "Beard": (0.9, 0, 0), "ManeA": (0, 0.10 * b, 0), "ManeB": (0, 0.08 * s(t, -0.8), 0)}, ed_fins(-0.16 - 0.03 * b, 0.5), both({"WhiskR": (0.05 * s(t, -0.7), 0, 0)}), level(("Neck1", 0.25, -0.62 + 0.02 * b), ("Neck2", 0.65, -1.20), ("Head", 1.05, -0.05 + 0.02 * b, 0.05)))
    return pose, (0, -1.35 + 0.10 * b, 0, 0, -0.3, 0)


def ed_wake(t):
    """one eye, then the head, then all of it: the roar is the longest in the sea"""
    a, z = ed_sleep(0), ed_idle(0)
    lift = (add(ed_stance(0.7), ed_neck(0.75, 0.25), ed_coil(1.15), ed_fins(-0.1), {"Jaw": (-0.08, 0, 0)}), (0, -0.8, 0.4, 0, -0.15, 0))
    tower = (add(ed_stance(1.15, 0.7, 0.55), ed_neck(1.35, 0, 0.05), ed_coil(0.95), ed_fins(0.45, -0.3), {"Jaw": (-0.12, 0, 0)}), (0, 0.2, 1.4, 0.10, 0, 0))
    roar = (add(ed_stance(1.35, 0.9, 0.6), ed_neck(0.95, 0, 0.16), ed_coil(0.9), ed_fins(0.6, -0.4), {"Jaw": (-0.90, 0, 0)}), (0, 0.4, -1.2, 0.06, 0, 0))
    pose, root = keys(t, (0, a), (0.22, lift), (0.40, tower, ease_out), (0.46, tower), (0.55, roar, back_out), (0.86, roar), (1, z))
    k, w = shake(t, 0.50, 0.97, 14)
    k = math.sin(math.pi * k)
    return add(pose, ed_flow(t * 3, 0.30 * k), {"Head": (0.02 * k * w, 0.06 * k * w + 0.22 * k * s(t * 2), 0.03 * k * w), "Jaw": (0.05 * k * w, 0, 0), "Beard": (0.2 * k, 0, 0.3 * k * w), "Tail": (0, 0.2 * k * w, 0)}, both({"EarR": (0, 0.10 * k * w, 0), "WhiskR": (-0.35 * k, 0.12 * k * w, 0)})), root


def ed_attack(t):
    """rears up out of its coils, hangs there, and drops on you with the whole jaw"""
    rest = ed_swim(0)
    rear = (add(ed_stance(1.35, 0.8, 0.6), ed_neck(1.45, 0, 0.16), ed_fins(0.75, -0.4), {"Jaw": (-0.52, 0, 0), "S2": (-0.36, 0.5, 0), "S3": (-0.06, 0.7, 0), "S4": (0, 0.75, 0), "S5": (0, 0.6, 0), "S6": (-0.2, 0.2, 0), "Tail": (-0.3, -0.2, 0), "Beard": (0.3, 0, 0)}), (0, 3.6, 4.0, 0.42, 0, 0))
    drop = (add(ed_stance(0.5, 0.2, 0.42), ed_neck(0.0, 0, 0.30), ed_fins(-0.3, 0.7), {"Jaw": (-1.0, 0, 0), "S2": (0.05, 0.1, 0), "S3": (0, 0.1, 0), "S5": (0, -0.1, 0), "Tail": (0, -0.2, 0)}, both({"WhiskR": (-0.8, 0, 0)}), {"Beard": (-0.8, 0, 0), "ManeA": (0.3, 0, 0), "ManeB": (0.3, 0, 0)}), (0, 3.2, -5.6, -0.12, 0, 0))
    bite = (add(ed_stance(0.35, 0.3, 0.45), ed_neck(-0.08, 0, -0.10), ed_fins(-0.35, 0.6), {"Jaw": (0.04, 0, 0), "S2": (0.05, 0, 0)}, both({"WhiskR": (0.4, 0, 0)}), {"Beard": (0.7, 0, 0), "ManeA": (-0.3, 0, 0), "ManeB": (-0.3, 0, 0)}), (0, 1.4, -7.6, -0.16, 0, 0))
    pose, root = keys(t, (0, rest), (0.32, rear, ease_out), (0.41, rear), (0.47, drop, ease_in), (0.52, bite, ease_in), (0.80, bite), (1, rest))
    k, w = shake(t, 0.52, 0.88, 6)  # shakes the catch, the shake running down to the tail
    return add(pose, {"Neck1": (0, 0.16 * k * w, 0), "Neck2": (0, 0.12 * k * w, 0), "Head": (0, 0.24 * k * w, 0.12 * k * w), "ManeA": (0, -0.4 * k * w, 0), "ManeB": (0, -0.4 * k * w, 0)}, both({"EarR": (0, 0.15 * k * w, 0)}),
               {n: (0, 0.20 * k * math.sin((t - 0.52) * TAU * 5 - 0.8 * i), 0) for i, n in enumerate(ED_CHAIN)}), root


ELDER_CLIPS = clipset("ElderSeaDragonClips", ed_swim, ed_chase, ed_idle, ed_sleep, ed_attack, ed_wake, (2.6, 1.2, 5.0, 5.6, 1.3, 2.0), hit=0.52)


# ================================================================ the family
STORMY, MOLTEN = (36, 50, 104), (70, 18, 34)  # the water of the two zones, for the previews


def eye(box, i, j, w=3, h=3, face="side", **k):
    return Eye(box, i, j, w, h, face, **k)


def wrap(box, i, j, w, h, fw=None, **k):
    """an eye that goes round the front corner of its box: looks ahead and to the side"""
    fw = fw or w
    a = dict(pupil_at=(0, max(0, h - 2 - (h > 3))), **k)
    f = dict(a, pupil_at=(fw - max(1, fw // 2), a["pupil_at"][1]))
    return [Eye(box, i, j, w, h, "side", **a), Eye(box, i, j, fw, h, "front", **f)]


NEON_EYE = dict(white=(255, 200, 30), pupil=(255, 200, 30), shine=None)  # sits on a neon box: only its eyelid matters
MOBS = [
    Mob("Thunder Shark", "ThunderShark", thunder_shark(), P_SHARK, thunder_shark_paint, SHARK_CLIPS, 25,
        wrap("Head", 0, 2, 4, 3, 3, white=(255, 240, 120), pupil=(16, 20, 56))),
    Mob("Storm Eel", "StormEel", storm_eel(), P_STORMEEL, storm_eel_paint, STORMEEL_CLIPS, 26,
        [eye("Goggles", 1, 1, 6, 5, white=(170, 246, 255), pupil=(38, 16, 66), pupil_at=(1, 2)),
         eye("Goggles", 0, 1, 2, 5, "front", white=(170, 246, 255), pupil=(38, 16, 66), pupil_at=(1, 2), shine=None)]),
    Mob("Tempest Ray", "TempestRay", tempest_ray(), P_RAY, tempest_ray_paint, TEMPEST_CLIPS, 24,
        [eye("EyeL", 0, 1, 4, 3, "left", white=(255, 240, 130), pupil=(12, 30, 60), pupil_at=(0, 1)), eye("EyeR", 0, 1, 4, 3, "right", white=(255, 240, 130), pupil=(12, 30, 60), pupil_at=(0, 1)),
         eye("EyeL", 0, 1, 5, 3, "front", white=(255, 240, 130), pupil=(12, 30, 60), pupil_at=(2, 1)), eye("EyeR", 0, 1, 5, 3, "front", white=(255, 240, 130), pupil=(12, 30, 60), pupil_at=(1, 1))]),
    Mob("Volt Jelly", "VoltJelly", volt_jelly(), P_JELLY, volt_jelly_paint, JELLY_CLIPS, 20,
        [eye("Base", 5, 2, 5, 4, "front", white=(255, 250, 200), pupil=(28, 14, 62), pupil_at=(2, 1))]),
    Mob("Cyclone Seahorse", "CycloneSeahorse", cyclone_seahorse(), P_SEAHORSE, cyclone_seahorse_paint, SEAHORSE_CLIPS, 20,
        [eye("Head", 2, 2, 5, 4, white=(255, 255, 250), pupil=(30, 40, 90), pupil_at=(1, 1), ring=(52, 26, 50))]),
    Mob("Drake Eel", "DrakeEel", drake_eel(), P_DRAKEEEL, drake_eel_paint, DRAKEEEL_CLIPS, 26,
        wrap("Head", 0, 2, 4, 3, 2, white=(255, 232, 90), pupil=(70, 8, 20))),
    Mob("Magma Turtle", "MagmaTurtle", magma_turtle(), P_TURTLE, magma_turtle_paint, TURTLE_CLIPS, 24,
        wrap("Head", 0, 3, 5, 4, 3, white=(255, 196, 60), pupil=(60, 16, 20))),
    Mob("Dragon Crab", "DragonCrab", dragon_crab(), P_CRAB, dragon_crab_paint, CRAB_CLIPS, 22,
        [eye("EyeL", 0, 1, 6, 5, "front", white=(255, 252, 236), pupil=(34, 18, 48), pupil_at=(2, 1)), eye("EyeR", 0, 1, 6, 5, "front", white=(255, 252, 236), pupil=(34, 18, 48), pupil_at=(1, 1)),
         eye("EyeL", 0, 1, 4, 5, "left", white=(255, 252, 236), pupil=(34, 18, 48), pupil_at=(0, 1)), eye("EyeR", 0, 1, 4, 5, "right", white=(255, 252, 236), pupil=(34, 18, 48), pupil_at=(0, 1))]),
    Mob("Treasure Mimic", "TreasureMimic", treasure_mimic(), P_MIMIC, treasure_mimic_paint, MIMIC_CLIPS, 20,
        [eye("EyeL", 1, 1, 6, 5, "front", white=(255, 246, 130), pupil=(34, 16, 26), pupil_at=(2, 1)), eye("EyeR", 1, 1, 6, 5, "front", white=(255, 246, 130), pupil=(34, 16, 26), pupil_at=(1, 1))]),
    Mob("Sea Drake", "SeaDrake", sea_drake(), P_SEADRAKE, sea_drake_paint, SEADRAKE_CLIPS, 26,
        [eye("Head", 0, 1, 6, 5, white=(255, 252, 240), pupil=(20, 26, 70), pupil_at=(0, 1)), eye("Head", 0, 1, 5, 5, "front", white=(255, 252, 240), pupil=(20, 26, 70), pupil_at=(1, 1))]),
    Mob("Elder Sea Dragon", "ElderSeaDragon", elder_sea_dragon(), P_ELDER, elder_paint, ELDER_CLIPS, 44,
        [eye("Gaze", 0, 0, 7, 4, **NEON_EYE), eye("Gaze", 0, 0, 4, 4, "front", **NEON_EYE)]),
]
WATER = {}
for m in MOBS:
    m.P["_b"] = {b.name: b for b in m.boxes}
    WATER[m.template] = STORMY if m.species in ("Thunder Shark", "Storm Eel", "Tempest Ray", "Volt Jelly", "Cyclone Seahorse") else MOLTEN
    separate(m)


# ================================================================ previews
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
    return _setup()


def show_only(built, template):
    """each guardian in front of the water of its own zone"""
    bpy.context.scene.world.color = tuple(lin(v) for v in WATER[template])
    _show(built, template)


if __name__ == "__main__":
    boxlib.setup_render, boxlib.show_only = setup_render, show_only
    run("LostStorm", MOBS, "mobs_lost_c.py")
