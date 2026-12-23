# Captain kit (2026-12-23): creature parts you bolt onto your boat (shark, angler, kraken, sea dragon:
# Bow, FinL / FinR, Tail and Mast each) and the matching captain outfits (hats and back pieces).
#
#   blender --background --factory-startup --python make_captain.py -- "<assets folder>"
#
# Writes assets/models/CaptainKit.glb (+ _manifest.json, _import.luau), src/shared/CaptainModels.luau,
# assets/blender/CaptainKit.blend and previews assets/previews/CaptainKit*.png.
# Conventions as in make_boats.py: Roblox coordinates, 1 unit = 1 stud, front = -Z. Every item is
# modelled around its mount point (0,0,0): Bow = bow tip at the waterline, Fin = hull side, Tail =
# stern, Mast = deck, hats = top of the head, backs = middle of the back. The mount is kept as a spot.
# Boat parts are sized for a 10 stud hull; BoatService scales them to the boat.
import bpy, math, os, sys, json
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm  # noqa: E402
import make_boats as mb  # noqa: E402
from make_boats import item, obox, ITEMS, TAU, lua_vec  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROJECT = os.path.dirname(ROOT)
ASSET_ID = 76572333253540  # uploaded 2026-12-23 with the user's OK

GREY, GREY_D, BELLY = (96, 124, 150), (62, 84, 108), (236, 240, 242)
WHITE, INK, GUM = (250, 250, 246), (28, 28, 38), (214, 74, 92)
ABYSS, ABYSS_L, LURE, PINK = (52, 46, 98), (92, 78, 160), (90, 255, 220), (255, 110, 210)
KRAKEN, KRAKEN_D, SUCKER, EYE = (150, 62, 176), (98, 36, 126), (255, 178, 206), (255, 220, 80)
JADE, JADE_D, GOLD, FIRE = (28, 168, 132), (16, 110, 96), (255, 200, 70), (255, 132, 40)
NAVY, SHELL_G, SHELL_D, SKIN = (32, 58, 110), (92, 170, 92), (54, 112, 66), (222, 190, 120)


def slab(part, pts, normal, t=0.16, inset=0.8):
    """A fin: flat outline `pts` (3D, any order round), thick in the middle and thin at the edge."""
    n = Vector(normal).normalized()
    P = [Vector(p) for p in pts]
    c = sum(P, Vector()) / len(P)
    edge = [part.vv(p) for p in P]
    a = [part.vv(c + (p - c) * inset + n * t) for p in P]
    b = [part.vv(c + (p - c) * inset - n * t) for p in P]
    k = len(P)
    faces = [part.f(a), part.f(list(reversed(b)))]
    for i in range(k):
        j = (i + 1) % k
        faces.append(part.f([edge[i], edge[j], a[j], a[i]]))
        faces.append(part.f([edge[j], edge[i], b[i], b[j]]))
    part._closed(faces)


def cone(part, base, tip, r, segs=6):
    part.cyl(base, tip, r, 0.02, segs=segs)


def curl(start, ax, up, length, turns=1.0, r0=1.0, n=18):
    """Tentacle path: runs along ax, then curls up in the ax/up plane."""
    ax, up = Vector(ax).normalized(), Vector(up).normalized()
    pts, p, ang = [Vector(start)], Vector(start), 0.0
    for i in range(n):
        u = (i + 1) / n
        ang += turns * TAU * (u ** 2.2) * 2.6 / n
        p = p + (ax * math.cos(ang) + up * math.sin(ang)) * (length / n) * (1 - 0.35 * u)
        pts.append(p.copy())
    return pts


def taper(n, r0, r1):
    return [r0 + (r1 - r0) * (i / (n - 1)) ** 0.8 for i in range(n)]


def tentacle(skin, suck, start, ax, up, length, r=0.34, turns=0.8):
    pts = curl(start, ax, up, length, turns)
    rr = taper(len(pts), r, 0.06)
    skin.tube([tuple(p) for p in pts], rr, segs=8)
    side = Vector(ax).normalized().cross(Vector(up).normalized())
    for i in range(2, len(pts) - 3, 2):  # suckers on the inside of the curl
        d = (pts[i + 1] - pts[i - 1]).normalized()
        inn = side.cross(d).normalized()
        for s in (-1, 1):
            q = pts[i] + inn * rr[i] * 0.86 + side * s * rr[i] * 0.4
            suck.ico(tuple(q), rr[i] * 0.34, 1)


def teeth(part, y, dy, rx, rz, cz, n=9, span=1.75, r=0.13, h=0.42):
    for i in range(n):
        a = -span + 2 * span * i / (n - 1)
        x, z = rx * math.sin(a), cz - rz * math.cos(a)
        cone(part, (x, y, z), (x * 0.94, y + dy * h * (0.8 + 0.35 * math.cos(a)), z + 0.05), r)


def eye(white, dark, x, y, z, s=0.36, angry=0.25, iris=None):
    side = 1 if x > 0 else -1
    n = Vector((side, 0.1, -0.35)).normalized()
    t = Vector((0, 1, 0)).cross(n).normalized()
    u = n.cross(t).normalized()
    c = Vector((x, y, z))
    obox(white, c, t * s, u * s, n * 0.1)
    f = t if t.z < 0 else -t
    obox(dark, c + n * 0.1 + f * s * 0.25, t * s * 0.42, u * s * 0.55, n * 0.06)
    if angry:  # a brow slanting down to the front
        b = (f * s * 1.15 - u * s * angry).normalized()
        obox(dark, c + u * s * 0.98 + n * 0.08, b * s * 1.15, (n.cross(b)).normalized() * 0.09, n * 0.12)


# ------------------------------------------------------------------------------------- shark
def shark():
    m = item("SharkBow", "Shark jaws over the bow")
    g, w, k, gum, ew = m.part("Skin", GREY), m.part("Teeth", WHITE), m.part("Dark", INK), m.part("Gums", GUM), m.part("EyeWhite", WHITE)
    belly = m.part("Belly", BELLY)
    g.ico((0, 1.0, 0.1), 1, 2, scale=(1.5, 0.82, 2.3))
    cone(g, (0, 1.12, -1.6), (0, 1.02, -2.9), 0.72, 10)
    belly.ico((0, -0.42, 0.25), 1, 2, scale=(1.28, 0.42, 1.9))
    gum.ico((0, 0.2, 0.1), 1, 2, scale=(1.22, 0.55, 1.75))
    teeth(w, 0.62, -1, 1.28, 2.0, 0.1, 11)
    teeth(w, -0.2, 1, 1.12, 1.68, 0.2, 9, h=0.36)
    for s in (-1, 1):
        eye(ew, k, s * 1.2, 1.25, -0.85, 0.34)
        for j in range(3):
            k.tube([(s * 1.42, 1.25, 0.6 + j * 0.34), (s * 1.5, 0.8, 0.66 + j * 0.34)], 0.05, segs=5)
    for s, nm in ((-1, "SharkFinL"), (1, "SharkFinR")):
        m = item(nm, "Pectoral fin")
        g, d = m.part("Skin", GREY), m.part("SkinDark", GREY_D)
        slab(g, [(-0.2 * s, 0, -1.3), (1.4 * s, -0.12, -0.7), (2.9 * s, -0.35, 0.9), (3.0 * s, -0.4, 1.5), (1.5 * s, -0.2, 0.9), (-0.2 * s, 0, 1.1)], (0, 1, 0), 0.2)
        slab(d, [(2.2 * s, -0.24, 0.35), (2.98 * s, -0.36, 0.95), (3.08 * s, -0.41, 1.56), (2.3 * s, -0.3, 1.2)], (0, 1, 0), 0.16)
    m = item("SharkTail", "Tail fin that swings behind the boat")
    g, d = m.part("Skin", GREY), m.part("SkinDark", GREY_D)
    g.cyl((0, 0.3, -0.5), (0, 0.45, 1.3), 0.62, 0.3, segs=10)
    slab(g, [(0, 0.3, 0.9), (0, 1.7, 1.9), (0, 3.1, 3.2), (0, 3.2, 3.5), (0, 1.5, 2.6), (0, 0.45, 2.1), (0, -0.7, 2.5), (0, -1.0, 2.6), (0, -0.5, 1.7)], (1, 0, 0), 0.17)
    slab(d, [(0, 2.35, 2.45), (0, 3.15, 3.2), (0, 3.28, 3.58), (0, 2.3, 3.02)], (1, 0, 0), 0.13)
    m = item("SharkMast", "Dorsal fin")
    g, d = m.part("Skin", GREY), m.part("SkinDark", GREY_D)
    slab(g, [(0, -0.1, -1.5), (0, 1.5, -0.7), (0, 2.8, 0.4), (0, 3.1, 0.95), (0, 1.6, 0.75), (0, -0.1, 1.3)], (1, 0, 0), 0.24)
    slab(d, [(0, 2.2, -0.08), (0, 2.84, 0.4), (0, 3.18, 1.02), (0, 2.2, 0.8)], (1, 0, 0), 0.17)
    d.cbox(0, -0.12, -0.1, 0.9, 0.2, 2.9, cut=0.2, bevel=0.06)


# ------------------------------------------------------------------------------------- angler
def angler():
    m = item("AnglerBow", "Deep sea angler face, all needle teeth")
    g, w, k, gum = m.part("Skin", ABYSS), m.part("Teeth", (232, 244, 236)), m.part("Dark", INK), m.part("Mouth", (120, 34, 84))
    gl = m.part("Glow", LURE, "Neon")
    g.ico((0, 1.15, 0.35), 1, 2, scale=(1.62, 1.12, 1.75))
    g.ico((0, -0.42, 0.05), 1, 2, scale=(1.6, 0.6, 2.05))
    gum.ico((0, 0.28, 0.2), 1, 2, scale=(1.36, 0.7, 1.6))
    teeth(w, 0.7, -1, 1.38, 1.62, 0.3, 9, 1.6, 0.1, 0.8)
    teeth(w, -0.2, 1, 1.42, 1.86, 0.1, 9, 1.5, 0.11, 0.95)
    for s in (-1, 1):
        gl.ico((s * 1.02, 1.72, -0.82), 0.3, 1)
        k.ico((s * 1.1, 1.74, -1.02), 0.16, 1)
        for j in range(4):
            gl.ico((s * (1.62 - j * 0.03), 0.95 - j * 0.12, 0.15 + j * 0.4), 0.1, 1)
    for j in range(4):
        cone(g, (0, 2.05 - j * 0.05, 0.0 + j * 0.42), (0, 2.65 - j * 0.1, 0.35 + j * 0.42), 0.15)
    for s, nm in ((-1, "AnglerFinL"), (1, "AnglerFinR")):
        m = item(nm, "Ragged fan fin with glowing spines")
        web, sp, gl = m.part("Web", ABYSS_L), m.part("Skin", ABYSS), m.part("Glow", LURE, "Neon")
        tips = [(2.0, 1.5, -0.7), (2.7, 0.9, 0.0), (2.9, 0.1, 0.8), (2.5, -0.6, 1.5)]
        edge = [(-0.1 * s, 0.35, -0.7)]
        for i, (x, y, z) in enumerate(tips):
            edge.append((x * s * 0.93, y * 0.93, z))
            if i < 3:
                nx = tips[i + 1]
                edge.append(((x + nx[0]) / 2 * s * 0.72, (y + nx[1]) / 2 * 0.72, (z + nx[2]) / 2 + 0.1))
        edge.append((-0.1 * s, -0.3, 0.8))
        slab(web, edge, (0.35 * s, 0.35, -0.75), 0.07, 0.86)
        for x, y, z in tips:
            sp.tube([(0, 0, 0), (x * s * 0.5, y * 0.58, z * 0.45), (x * s, y, z)], [0.16, 0.11, 0.05], segs=6)
            gl.ico((x * s, y, z), 0.17, 1)
    m = item("AnglerTail", "Round fan tail with glowing spots")
    web, sp, gl = m.part("Web", ABYSS_L), m.part("Skin", ABYSS), m.part("Glow", PINK, "Neon")
    sp.cyl((0, 0.3, -0.5), (0, 0.4, 1.0), 0.66, 0.34, segs=10)
    ed, n = [(0, 0.15, 0.7)], 6
    for i in range(n):
        a = -1.15 + 2.3 * i / (n - 1)
        ed.append((0, 0.4 + 2.2 * math.sin(a), 0.8 + 2.2 * math.cos(a)))
        if i < n - 1:
            a2 = a + 1.15 / (n - 1)
            ed.append((0, 0.4 + 1.75 * math.sin(a2), 0.8 + 1.75 * math.cos(a2)))
    slab(web, ed, (1, 0, 0), 0.09, 0.88)
    for i in range(n):
        a = -1.15 + 2.3 * i / (n - 1)
        q = (0, 0.4 + 2.25 * math.sin(a), 0.8 + 2.25 * math.cos(a))
        sp.tube([(0, 0.4, 0.7), q], [0.14, 0.05], segs=6)
        gl.ico(q, 0.15, 1)
    m = item("AnglerMast", "The lure: a glowing lantern on a bendy rod over your boat")
    sp, gl, cap = m.part("Skin", ABYSS), m.part("Glow", LURE, "Neon"), m.part("Cap", ABYSS_L)
    sp.cbox(0, -0.1, 0, 1.0, 0.35, 1.0, cut=0.25, bevel=0.1)
    path = [(0, 0.1, 0), (0, 1.8, 0.5), (0, 3.4, 0.3), (0, 4.5, -0.8), (0, 4.9, -2.3), (0, 4.6, -3.6), (0, 4.0, -4.2)]
    sp.tube(path, [0.3, 0.24, 0.2, 0.16, 0.13, 0.1, 0.08], segs=8)
    for i in range(1, 5):
        x, y, z = path[i]
        cone(sp, (0, y, z), (0, y + 0.45, z + 0.35), 0.12)
    gl.ico((0, 3.45, -4.35), 0.55, 2)
    cap.cyl((0, 3.75, -4.33), (0, 4.1, -4.25), 0.36, 0.1, segs=8)
    for s in (-1, 1):
        gl.tube([(s * 0.2, 3.05, -4.35), (s * 0.35, 2.6, -4.2), (s * 0.3, 2.2, -4.35)], [0.07, 0.05, 0.03], segs=5)


# ------------------------------------------------------------------------------------- kraken
def kraken():
    m = item("KrakenBow", "Kraken head hugging the bow")
    g, d, su, ey, k = m.part("Skin", KRAKEN), m.part("SkinDark", KRAKEN_D), m.part("Suckers", SUCKER), m.part("Eyes", EYE, "Neon"), m.part("Dark", INK)
    g.ico((0, 1.25, 0.5), 1, 2, scale=(1.55, 1.25, 1.6))
    g.cyl((0, 1.9, 0.9), (0, 3.2, 2.2), 1.15, 0.16, segs=12)
    for s in (-1, 1):
        ey.ico((s * 0.95, 1.4, -0.68), 0.5, 2)
        k.ico((s * 1.0, 1.38, -1.1), 0.3, 1, scale=(0.42, 1.15, 0.42))
        obox(d, (s * 0.98, 1.92, -0.85), (0.55, -0.2 * s * s if s > 0 else 0.2, 0), (0.03, 0.13, 0), (0, 0, 0.3))
        for j in range(3):
            d.ico((s * (0.75 - j * 0.12), 2.35 + j * 0.28, 0.9 + j * 0.42), 0.17, 1)
    cone(k, (0, 0.55, -0.9), (0, 0.0, -1.35), 0.3, 8)
    for s in (-1, 1):
        tentacle(g, su, (s * 0.5, 0.3, -0.6), (s * 0.35, -0.25, -1), (0, 1, 0), 3.8, 0.34, 0.8)
        tentacle(g, su, (s * 1.0, 0.4, 0.0), (s * 1.0, -0.35, -0.75), (0, 1, 0), 3.3, 0.32, 0.9)
    for s, nm in ((-1, "KrakenFinL"), (1, "KrakenFinR")):
        m = item(nm, "Two paddling tentacles")
        g, su = m.part("Skin", KRAKEN), m.part("Suckers", SUCKER)
        tentacle(g, su, (-0.2 * s, 0.1, -0.7), (s, 0.1, 0.55), (0, 1, 0.1), 4.0, 0.42, 0.7)
        tentacle(g, su, (-0.2 * s, 0.0, 0.6), (s * 0.9, -0.1, 0.9), (0, 1, 0), 3.2, 0.36, 0.9)
    m = item("KrakenTail", "Five trailing tentacles")
    g, su, d = m.part("Skin", KRAKEN), m.part("Suckers", SUCKER), m.part("SkinDark", KRAKEN_D)
    d.ico((0, 0.35, 0.1), 1, 2, scale=(1.35, 0.75, 0.8))
    for i in range(5):
        a = -0.62 + 0.31 * i
        tentacle(g, su, (math.sin(a) * 1.3, 0.3, 0.4), (math.sin(a), 0.05 * (i % 2), math.cos(a)), (0, 1, 0), 3.9 + 0.7 * (i % 2), 0.34, 0.55 + 0.2 * (i % 2))
    m = item("KrakenMast", "A raised tentacle holding a pirate lantern")
    g, su, d = m.part("Skin", KRAKEN), m.part("Suckers", SUCKER), m.part("SkinDark", KRAKEN_D)
    br, gl = m.part("Brass", GOLD, "Metal"), m.part("Glow", FIRE, "Neon")
    d.ico((0, 0.05, 0), 1, 2, scale=(0.95, 0.4, 0.95))
    pts = [(0, 0, 0), (0, 1.4, 0.45), (0, 2.8, 0.4), (0, 4.0, -0.2), (0, 4.5, -1.1), (0, 4.2, -1.9), (0, 3.7, -1.9), (0, 3.65, -1.5)]
    g.tube(pts, [0.5, 0.42, 0.34, 0.27, 0.22, 0.17, 0.12, 0.07], segs=9)
    for i in range(1, 5):
        for s in (-1, 1):
            su.ico((s * 0.16, pts[i][1], pts[i][2] - 0.38 + i * 0.03), 0.12, 1)
    br.tube([(0, 3.95, -1.9), (0, 3.3, -1.95)], 0.05, segs=5)
    br.cyl((0, 3.3, -1.95), (0, 3.05, -1.95), 0.12, 0.42, segs=8)
    gl.cyl((0, 3.05, -1.95), (0, 2.35, -1.95), 0.32, 0.32, segs=8)
    br.cyl((0, 2.35, -1.95), (0, 2.2, -1.95), 0.42, 0.38, segs=8)
    for j in range(4):
        a = TAU * j / 4 + 0.4
        br.tube([(0.36 * math.cos(a), 3.05, -1.95 + 0.36 * math.sin(a)), (0.36 * math.cos(a), 2.35, -1.95 + 0.36 * math.sin(a))], 0.045, segs=5)


# ------------------------------------------------------------------------------------- dragon
def wing(web, bone, s, scale=1.0, base=(0, 0, 0)):
    b = Vector(base)

    def P(x, y, z):
        return tuple(b + Vector((x * s, y, z)) * scale)
    elbow = (1.2, 1.7, 0.1)
    tips = [(3.6, 2.9, 0.8), (3.5, 1.2, 1.7), (2.4, -0.1, 2.0)]
    edge = [P(0, 0.2, -0.2), P(*elbow), P(*tips[0]), P(2.9, 1.8, 1.05), P(*tips[1]), P(2.5, 0.65, 1.5), P(*tips[2]), P(1.1, 0.2, 1.1), P(0, -0.35, 0.9)]
    n = (Vector(edge[2]) - Vector(edge[0])).cross(Vector(edge[6]) - Vector(edge[0]))
    slab(web, edge, n, 0.06 * scale, 0.9)
    bone.tube([P(0, 0.15, -0.2), P(*elbow)], [0.24 * scale, 0.17 * scale], segs=7)
    for t in tips:
        mid = tuple((elbow[a] + t[a]) / 2 + (0.18 if a == 1 else 0) for a in range(3))
        bone.tube([P(*elbow), P(*mid), P(*t)], [0.16 * scale, 0.11 * scale, 0.04 * scale], segs=6)
    cone(bone, P(*elbow), P(1.25, 2.35, -0.2), 0.14 * scale)


def dragon_head(g, d, go, w, k, fi, s=1.0, o=(0, 0, 0)):
    def P(x, y, z):
        return (o[0] + x * s, o[1] + y * s, o[2] + z * s)
    g.ico(P(0, 1.6, -0.5), s, 2, scale=(0.95, 0.85, 1.05))
    g.cbox(P(0, 0, -1.7)[0], P(0, 1.35, 0)[1], P(0, 0, -1.75)[2], 1.15 * s, 0.62 * s, 1.7 * s, cut=0.28 * s, bevel=0.14 * s)
    d.cbox(P(0, 0, 0)[0], P(0, 0.78, 0)[1], P(0, 0, -1.45)[2], 0.98 * s, 0.32 * s, 1.7 * s, cut=0.22 * s, bevel=0.1 * s)
    fi.cbox(P(0, 0, 0)[0], P(0, 1.08, 0)[1], P(0, 0, -1.3)[2], 0.8 * s, 0.28 * s, 1.5 * s, cut=0.15 * s, bevel=0.04 * s)
    for sx in (-1, 1):
        for j in range(4):
            cone(w, P(sx * 0.5, 1.38, -2.4 + j * 0.42), P(sx * 0.5, 1.02, -2.42 + j * 0.42), 0.09 * s, 5)
        eye(m_eye[0], k, *P(sx * 0.82, 1.95, -1.0), 0.26 * s, 0.35)
        go.tube([P(sx * 0.45, 2.3, -0.2), P(sx * 0.75, 2.9, 0.35), P(sx * 0.95, 3.15, 1.1), P(sx * 0.85, 3.6, 1.6)], [0.22 * s, 0.17 * s, 0.11 * s, 0.03 * s], segs=7)
        go.tube([P(sx * 0.5, 1.7, -2.5), P(sx * 1.1, 1.75, -2.9), P(sx * 1.6, 1.4, -2.5), P(sx * 1.9, 1.7, -1.9)], [0.08 * s, 0.07 * s, 0.05 * s, 0.02 * s], segs=5)
        slab(go, [P(sx * 0.85, 1.7, -0.3), P(sx * 1.55, 2.2, 0.35), P(sx * 1.2, 1.65, 0.3), P(sx * 1.5, 1.35, 0.6), P(sx * 0.85, 1.2, 0.2)], (0.3 * sx, 0.1, -1), 0.05 * s)
        go.ico(P(sx * 0.3, 1.98, -2.5), 0.13 * s, 1)
    for j in range(3):
        cone(go, P(0, 2.35 - j * 0.12, -0.5 + j * 0.45), P(0, 2.95 - j * 0.15, -0.1 + j * 0.5), 0.15 * s)


m_eye = [None]


def dragon():
    m = item("DragonBow", "Sea dragon figurehead with fire in its mouth")
    g, d, go, w, k, fi = m.part("Skin", JADE), m.part("SkinDark", JADE_D), m.part("Gold", GOLD, "Metal"), m.part("Teeth", WHITE), m.part("Dark", INK), m.part("Fire", FIRE, "Neon")
    m_eye[0] = m.part("EyeWhite", WHITE)
    g.tube([(0, -0.2, 1.4), (0, 0.4, 0.5), (0, 1.0, 0.0), (0, 1.5, -0.4)], [1.1, 0.95, 0.8, 0.75], segs=10)
    d.tube([(0, -0.55, 0.7), (0, 0.1, -0.25), (0, 0.7, -0.65)], [0.7, 0.62, 0.5], segs=8)
    dragon_head(g, d, go, w, k, fi)
    for s, nm in ((-1, "DragonFinL"), (1, "DragonFinR")):
        m = item(nm, "Dragon wing")
        wing(m.part("Web", (255, 120, 84)), m.part("Skin", JADE), s, 1.05)
    m = item("DragonTail", "Spiked tail with a flame tip")
    g, go, fi = m.part("Skin", JADE), m.part("Gold", GOLD, "Metal"), m.part("Fire", FIRE, "Neon")
    pts = [(0, 0.3, -0.5), (0, 0.25, 0.7), (0, 0.35, 1.9), (0, 0.9, 3.0), (0, 1.9, 3.7), (0, 2.9, 3.8)]
    g.tube(pts, [0.72, 0.6, 0.45, 0.33, 0.24, 0.14], segs=10)
    for i in range(5):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        c, r = (a + b) / 2, 0.6 - i * 0.09
        up = Vector((1, 0, 0)).cross((b - a).normalized())
        up = up if up.y > 0 or i > 3 else -up
        up = -up if i == 4 and up.z < 0 else up
        cone(go, tuple(c + up * r * 0.6), tuple(c + up * (r + 0.6)), 0.18)
    slab(fi, [(0, 2.7, 3.75), (0, 3.3, 3.2), (0, 3.7, 3.5), (0, 4.5, 3.7), (0, 3.9, 4.0), (0, 3.6, 4.5)], (1, 0, 0), 0.16)
    m = item("DragonMast", "Golden trident with a fire pearl")
    go, fi, d = m.part("Gold", GOLD, "Metal"), m.part("Fire", FIRE, "Neon"), m.part("Skin", JADE)
    d.cyl((0, -0.1, 0), (0, 0.45, 0), 0.6, 0.35, segs=8)
    go.cyl((0, 0.3, 0), (0, 3.6, 0), 0.14, 0.12, segs=8)
    go.tube([(-0.95, 4.6, 0), (-0.9, 3.8, 0), (-0.5, 3.4, 0), (0.5, 3.4, 0), (0.9, 3.8, 0), (0.95, 4.6, 0)], 0.13, segs=7)
    for x, y in ((-0.95, 4.6), (0.95, 4.6), (0, 4.9)):
        cone(go, (x, y, 0), (x, y + 0.7, 0), 0.22, 4)
    go.cyl((0, 3.5, 0), (0, 4.9, 0), 0.12, 0.1, segs=7)
    fi.ico((0, 2.6, 0), 0.42, 2)
    for s in (-1, 1):
        go.tube([(0, 1.9, 0), (s * 0.5, 2.3, 0), (s * 0.5, 2.9, 0), (0, 3.3, 0)], 0.06, segs=5)


# ------------------------------------------------------------------------------------- outfits
def hats():
    m = item("CaptainHat", "Sea captain's cap")  # mount = top of the head
    w, n, go, k = m.part("Cap", WHITE), m.part("Band", NAVY), m.part("Gold", GOLD, "Metal"), m.part("Dark", INK)
    n.cyl((0, -0.3, 0), (0, 0.05, 0), 0.72, 0.74, segs=16)
    w.cyl((0, 0.05, 0), (0, 0.3, 0.02), 0.74, 0.98, segs=16)
    w.cyl((0, 0.3, 0.02), (0, 0.48, 0.05), 0.98, 0.8, segs=16)
    go.tube([(0.74 * math.sin(a), -0.22, -0.74 * math.cos(a)) for a in [-1.3 + 2.6 * i / 10 for i in range(11)]], 0.045, segs=5)
    slab(k, [(-0.62, -0.28, -0.42), (-0.5, -0.36, -0.95), (0, -0.4, -1.12), (0.5, -0.36, -0.95), (0.62, -0.28, -0.42)], (0, 1, 0.1), 0.05)
    go.tube([(0, 0.3, -0.93), (0, -0.05, -0.82)], 0.04, segs=5)
    go.tube([(-0.17, 0.05, -0.83), (-0.1, -0.06, -0.84), (0.1, -0.06, -0.84), (0.17, 0.05, -0.83)], 0.04, segs=5)
    go.tube([(0.08 * math.cos(a), 0.33 + 0.08 * math.sin(a), -0.95) for a in [TAU * i / 8 for i in range(8)]], 0.03, segs=5, loop=True)

    m = item("SharkHood", "A shark that swallowed your head")
    g, w, k, ew, gum = m.part("Skin", GREY), m.part("Teeth", WHITE), m.part("Dark", INK), m.part("EyeWhite", WHITE), m.part("Gums", GUM)
    g.ico((0, -0.05, 0.05), 1, 2, scale=(0.92, 0.66, 1.05))
    cone(g, (0, 0.05, -0.72), (0, -0.02, -1.4), 0.46, 10)
    gum.ico((0, -0.32, -0.02), 1, 2, scale=(0.84, 0.3, 0.98))
    teeth(w, -0.36, -1, 0.82, 0.95, 0.0, 9, 1.5, 0.08, 0.24)
    slab(g, [(0, 0.45, -0.35), (0, 1.25, 0.25), (0, 1.2, 0.45), (0, 0.4, 0.5)], (1, 0, 0), 0.1)
    slab(g, [(0, 0.1, 0.9), (0, 0.75, 1.6), (0, 0.15, 1.35), (0, -0.4, 1.6)], (1, 0, 0), 0.08)
    for s in (-1, 1):
        eye(ew, k, s * 0.74, 0.18, -0.55, 0.19)

    m = item("AnglerHat", "Angler hood with a lure that lights your way")
    g, gl, w, k, fin = m.part("Skin", ABYSS), m.part("Glow", LURE, "Neon"), m.part("Teeth", (232, 244, 236)), m.part("Dark", INK), m.part("Web", ABYSS_L)
    g.ico((0, -0.05, 0.05), 1, 2, scale=(0.92, 0.7, 0.98))
    teeth(w, -0.36, -1, 0.82, 0.9, 0.0, 8, 1.4, 0.055, 0.42)
    g.tube([(0, 0.5, 0.1), (0, 1.25, 0.05), (0, 1.6, -0.5), (0, 1.45, -1.15), (0, 1.15, -1.35)], [0.12, 0.09, 0.07, 0.05, 0.04], segs=7)
    gl.ico((0, 0.95, -1.4), 0.24, 2)
    for s in (-1, 1):
        gl.ico((s * 0.55, 0.28, -0.62), 0.17, 1)
        k.ico((s * 0.58, 0.29, -0.74), 0.09, 1)
        slab(fin, [(s * 0.8, 0.1, -0.1), (s * 1.45, 0.55, 0.3), (s * 1.3, 0.1, 0.4), (s * 1.4, -0.3, 0.55), (s * 0.8, -0.3, 0.3)], (0.2 * s, 0, -1), 0.04)

    m = item("KrakenHat", "Baby kraken holding on tight")
    g, d, su, ey, k = m.part("Skin", KRAKEN), m.part("SkinDark", KRAKEN_D), m.part("Suckers", SUCKER), m.part("Eyes", EYE, "Neon"), m.part("Dark", INK)
    g.ico((0, 0.35, 0.05), 1, 2, scale=(0.88, 0.78, 0.86))
    g.cyl((0, 0.75, 0.15), (0, 1.75, 0.6), 0.66, 0.1, segs=12)
    for s in (-1, 1):
        ey.ico((s * 0.42, 0.4, -0.66), 0.23, 1)
        k.ico((s * 0.44, 0.39, -0.85), 0.14, 1, scale=(0.42, 1.15, 0.45))
        d.ico((s * 0.4, 0.95, 0.0), 0.11, 1)
    for i in range(8):
        a = TAU * (i + 0.5) / 8
        x, z = math.sin(a), -math.cos(a)
        g.tube([(x * 0.6, -0.05, z * 0.6), (x * 0.86, -0.25, z * 0.86), (x * 0.92, -0.62, z * 0.92), (x * 1.12, -0.82, z * 1.12), (x * 1.24, -0.62, z * 1.24)], [0.2, 0.17, 0.13, 0.09, 0.04], segs=7)
        su.ico((x * 1.0, -0.5, z * 1.0), 0.07, 1)

    m = item("DragonHelm", "Sea dragon helm with golden horns")
    g, d, go, fi = m.part("Skin", JADE), m.part("SkinDark", JADE_D), m.part("Gold", GOLD, "Metal"), m.part("Fire", FIRE, "Neon")
    g.ico((0, -0.05, 0.05), 1, 2, scale=(0.9, 0.66, 0.96))
    d.cyl((0, -0.4, 0.05), (0, -0.2, 0.05), 0.9, 0.9, segs=14)
    slab(go, [(-0.6, -0.12, -0.8), (0, 0.45, -0.88), (0.6, -0.12, -0.8), (0, -0.3, -1.12)], (0, 0.15, -1), 0.06)
    fi.ico((0, 0.02, -1.0), 0.16, 1)
    for s in (-1, 1):
        go.tube([(s * 0.6, 0.35, 0.0), (s * 1.0, 0.65, 0.2), (s * 1.15, 1.1, 0.45), (s * 0.95, 1.65, 0.6)], [0.2, 0.16, 0.1, 0.03], segs=7)
        slab(go, [(s * 0.85, 0.05, 0.0), (s * 1.4, 0.35, 0.5), (s * 1.15, 0.0, 0.5), (s * 1.35, -0.3, 0.7), (s * 0.85, -0.3, 0.45)], (0.3 * s, 0, -1), 0.04)
    for j in range(4):
        cone(fi, (0, 0.55 - j * 0.1, -0.35 + j * 0.36), (0, 1.1 - j * 0.12, -0.05 + j * 0.42), 0.13)


def backs():
    m = item("TurtlePack", "Turtle shell backpack")  # mount = middle of the back, sticks out to +Z
    g, d, s_ = m.part("Shell", SHELL_G), m.part("ShellDark", SHELL_D), m.part("Rim", SKIN)
    s_.ico((0, 0, 0.12), 1, 2, scale=(1.12, 1.35, 0.3))
    g.ico((0, 0, 0.2), 1, 2, scale=(0.98, 1.2, 0.62))
    for x, y, r in ((0, 0, 0.36), (0, 0.72, 0.27), (0, -0.72, 0.27), (0.56, 0.36, 0.25), (-0.56, 0.36, 0.25), (0.56, -0.36, 0.25), (-0.56, -0.36, 0.25)):
        z = 0.2 + 0.62 * math.sqrt(max(0.05, 1 - (x / 0.98) ** 2 - (y / 1.2) ** 2))
        nrm = Vector((x / 0.96, y / 1.44, (z - 0.2) / 0.38)).normalized()
        c = Vector((x, y, z))
        d.cyl(tuple(c - nrm * 0.1), tuple(c + nrm * 0.07), r, r * 0.8, segs=6)

    m = item("SharkFinPack", "Dorsal fin for your back")
    g, d, k = m.part("Skin", GREY), m.part("SkinDark", GREY_D), m.part("Strap", INK)
    k.cbox(0, -0.75, 0.05, 0.75, 1.5, 0.16, cut=0.15, bevel=0.04)
    slab(g, [(0, 0.85, 0.05), (0, 0.55, 0.9), (0, 0.0, 1.55), (0, -0.4, 1.75), (0, -0.3, 0.95), (0, -0.8, 0.05)], (1, 0, 0), 0.16)
    slab(d, [(0, 0.28, 1.2), (0, -0.02, 1.58), (0, -0.44, 1.8), (0, -0.35, 1.3)], (1, 0, 0), 0.12)

    m = item("JellyCape", "A jellyfish riding on your shoulders")
    b, gl, pk = m.part("Bell", (255, 150, 220), "Glass", 0.15), m.part("Glow", (130, 230, 255), "Neon"), m.part("Frill", (255, 205, 240))
    b.ico((0, 0.75, 0.45), 1, 2, scale=(1.05, 0.62, 0.72))
    gl.ico((0, 0.72, 0.45), 1, 1, scale=(0.5, 0.3, 0.36))
    for i in range(9):
        a = TAU * i / 9
        x, z = 0.92 * math.cos(a), 0.45 + 0.6 * math.sin(a)
        pk.ico((x, 0.45, z), 0.2, 1)
    for i in range(6):
        x = -0.7 + 0.28 * i
        z = 0.5 + 0.12 * (i % 2)
        L = 2.1 + 0.4 * (i % 3)
        (gl if i % 2 else pk).tube([(x, 0.4, z), (x + 0.12, 0.4 - L * 0.3, z + 0.12), (x - 0.12, 0.4 - L * 0.65, z + 0.05), (x + 0.08, 0.4 - L, z + 0.2)], [0.1, 0.085, 0.07, 0.03], segs=6)

    m = item("DragonWings", "Sea dragon wings")
    web, bone, go = m.part("Web", (255, 120, 84)), m.part("Skin", JADE), m.part("Gold", GOLD, "Metal")
    go.cbox(0, -0.45, 0.08, 0.6, 1.0, 0.2, cut=0.15, bevel=0.05)
    for s in (-1, 1):
        wing(web, bone, s, 0.85, (s * 0.2, 0.2, 0.2))

    m = item("PearlTrident", "Royal trident with a glowing pearl")
    go, pe, k = m.part("Gold", GOLD, "Metal"), m.part("Pearl", (235, 250, 255), "Neon"), m.part("Strap", NAVY)
    k.cbox(0, -0.3, 0.05, 0.5, 0.5, 0.14, cut=0.1, bevel=0.03)
    ang = 0.6

    def R(x, y):
        return (x * math.cos(ang) + y * math.sin(ang), -x * math.sin(ang) + y * math.cos(ang), 0.28)
    go.tube([R(0, -2.3), R(0, 1.6)], 0.085, segs=8)
    go.tube([R(-0.55, 2.35), R(-0.52, 1.85), R(-0.28, 1.55), R(0.28, 1.55), R(0.52, 1.85), R(0.55, 2.35)], 0.08, segs=6)
    go.tube([R(0, 1.5), R(0, 2.5)], 0.075, segs=6)
    for x, y in ((-0.55, 2.35), (0.55, 2.35), (0, 2.5)):
        cone(go, R(x, y), R(x, y + 0.45), 0.15, 4)
    pe.ico(R(0, 1.3), 0.24, 2)
    pe.ico(R(0, -2.3), 0.14, 1)


# ------------------------------------------------------------------------------------- export
def export():
    manifest = {"version": 1, "models": {}}
    for i, (model, info) in enumerate(ITEMS):
        empty = bpy.data.objects.new(model.name, None)
        bpy.context.scene.collection.objects.link(empty)
        mins, maxs = [1e9] * 3, [-1e9] * 3
        for p in model.parts:
            for v in p.bm.verts:
                q = bm.B2R(v.co)
                for a in range(3):
                    mins[a], maxs[a] = min(mins[a], q[a]), max(maxs[a], q[a])
        off = [-(mins[0] + maxs[0]) / 2, -mins[1], -(mins[2] + maxs[2]) / 2]
        for p in model.parts:
            for v in p.bm.verts:
                q = bm.B2R(v.co)
                v.co = bm.R2B(*[q[a] + off[a] for a in range(3)])
        mins, maxs = [mins[a] + off[a] for a in range(3)], [maxs[a] + off[a] for a in range(3)]
        parts = {}
        for p in model.parts:
            obj = p.finish(empty)
            parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency, "tris": sum(len(f.vertices) - 2 for f in obj.data.polygons)}
        manifest["models"][model.name] = {"bboxMin": [round(v, 4) for v in mins], "bboxMax": [round(v, 4) for v in maxs], "parts": parts, "mount": [round(o, 4) for o in off]}
        info.update(empty=empty, off=off, mn=mins, mx=maxs)
        empty.location = bm.R2B((i % 9) * 9, 0, (i // 9) * 14)
        print("ITEM", model.name, [round(maxs[a] - mins[a], 2) for a in range(3)], "tris", sum(v["tris"] for v in parts.values()))
    md = os.path.join(ROOT, "models")
    json.dump(manifest, open(os.path.join(md, "CaptainKit_manifest.json"), "w", newline="\n"), indent=1)
    bpy.ops.export_scene.gltf(filepath=os.path.join(md, "CaptainKit.glb"), export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
    rows, L = [], ["-- Written by assets/blender/make_captain.py: don't edit by hand, re-run the script.",
                   "-- Captain kit (ServerStorage.CaptainKit.<name>, pivot = bottom centre, front = -Z). mount = where the",
                   "-- piece attaches (bow tip, hull side, stern, deck, top of the head, middle of the back), measured from",
                   "-- the pivot. Data and unlocks: shared/CaptainKit.luau.", "return {"]
    for n, mi in manifest["models"].items():
        ps = ",".join(f'["{s}"]={{c={{{d["color"][0]},{d["color"][1]},{d["color"][2]}}},m="{d["material"]}",t={d["transparency"]}}}' for s, d in mi["parts"].items())
        mn, mx = mi["bboxMin"], mi["bboxMax"]
        rows.append(f"  {n}={{min={{{mn[0]},{mn[1]},{mn[2]}}},max={{{mx[0]},{mx[1]},{mx[2]}}},parts={{{ps}}}}},")
        L.append(f"\t{n} = {{ size = {lua_vec([mx[a] - mn[a] for a in range(3)])}, mount = {lua_vec(mi['mount'])} }},")
    L.append("}")
    open(os.path.join(PROJECT, "src", "shared", "CaptainModels.luau"), "w", newline="\n").write("\n".join(L) + "\n")
    body = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reef_import_body.luau")).read()
    _, rest = body.split("\n", 1)
    rest = rest.replace('name ~= "ReefFloor"', "true").replace("Build ReefKit templates", "Build CaptainKit templates")
    with open(os.path.join(md, "CaptainKit_import.luau"), "w", newline="\n") as fh:
        fh.write("-- Written by assets/blender/make_captain.py. Set ASSET_ID in the script to the uploaded model's id first.\n")
        fh.write("local MANIFEST = {\n" + "\n".join(rows) + f'\n}}\nlocal KIT, IMPORT, ASSET = "CaptainKit", "CaptainKitImport", {ASSET_ID}\n' + rest)


def preview():
    """Each boat set mounted on a hull (the Skiff), then the outfits on a stand-in head and body."""
    info = {i["id"]: i for _, i in ITEMS}
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.view_settings.view_transform = "Standard"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = "STUDIO", "MATERIAL", True, True
    world = bpy.data.worlds.new("W")
    world.color = (0.05, 0.22, 0.36)
    sc.view_settings.exposure = 1.15
    sc.world = world
    cd = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1800, 1000

    def put(i, x, y, z):  # mount point at (x, y, z)
        o = i["off"]
        i["empty"].location = bm.R2B(x - o[0], y - o[1], z - o[2])

    def shoot(path, target, at, lens=40):
        t = bm.R2B(*target)
        cam.location = bm.R2B(*at)
        cam.rotation_euler = (Vector(t) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cd.lens = lens
        sc.render.filepath = os.path.join(ROOT, "previews", path)
        bpy.ops.render.render(write_still=True)

    n0 = len(ITEMS)
    hulls = []
    for f in (mb.dinghy, mb.skiff, mb.speedboat, mb.storm_cruiser):
        f()
    for model, i in ITEMS[n0:]:
        e = bpy.data.objects.new(model.name, None)
        sc.collection.objects.link(e)
        for p in model.parts:
            p.finish(e)
        hulls.append((e, i))
    dims = [(8, 3.6, 0.7), (10, 4.2, 0.65), (12, 4.8, 0.75), (15, 5.6, 0.85)]
    for j, S in enumerate(("Shark", "Angler", "Kraken", "Dragon")):
        L, B, wl = dims[j]
        x = j * 17
        hulls[j][0].location = bm.R2B(x, 0, 0)
        k = L / 10
        for nm, p in (("Bow", (0, wl + 0.3, -L / 2 + 0.7)), ("FinL", (-B / 2, wl + 0.35, 0.2)), ("FinR", (B / 2, wl + 0.35, 0.2)), ("Tail", (0, wl + 0.2, L / 2 - 0.2)), ("Mast", (0, 1.7 * max(1, k * 0.95), L / 2 - 1.6))):
            i = info[S + nm]
            i["empty"].scale = (k, k, k)
            o = i["off"]
            i["empty"].location = bm.R2B(x + p[0] - o[0] * k, p[1] - o[1] * k, p[2] - o[2] * k)
    outfits = [i for _, i in ITEMS[:n0] if not i["id"].startswith(("SharkB", "SharkFinL", "SharkFinR", "SharkT", "SharkM", "AnglerB", "AnglerF", "AnglerT", "AnglerM", "KrakenB", "KrakenF", "KrakenT", "KrakenM", "DragonB", "DragonFin", "DragonT", "DragonM"))]
    body = bm.Model("Dummy")
    skin, shirt = body.part("Skin", (240, 196, 150)), body.part("Shirt", (70, 130, 190))
    for j, i in enumerate(outfits):
        x, z = 0 + (j % 5) * 6.5, 60
        if j >= 5:
            z = 80
        top = 5.2
        skin.cbox(x, top - 1.2, z, 1.2, 1.2, 1.2, cut=0.3, bevel=0.15)
        shirt.cbox(x, top - 3.2, z, 2, 2, 1, cut=0.15, bevel=0.1)
        for s in (-1, 1):
            skin.cbox(x + s * 1.5, top - 3.2, z, 1, 2, 1, cut=0.15, bevel=0.1)
            shirt.cbox(x + s * 0.5, top - 5.2, z, 0.98, 2, 1, cut=0.15, bevel=0.1)
        put(i, x, top if j < 5 else top - 2.1, z if j < 5 else z + 0.5)
    e = bpy.data.objects.new("Dummy", None)
    sc.collection.objects.link(e)
    for p in body.parts:
        p.finish(e)
    everything = [o for o in bpy.data.objects if o.type == "MESH"]

    def only(x0, x1, z0, z1):  # hide what isn't in this part of the scene
        bpy.context.view_layer.update()
        for o in everything:
            q = bm.B2R(o.matrix_world @ Vector(o.bound_box[0]))
            o.hide_render = not (x0 < q[0] < x1 and z0 < q[2] < z1)

    sc.render.resolution_x, sc.render.resolution_y = 900, 640
    for j, S in enumerate(("Shark", "Angler", "Kraken", "Dragon")):
        only(j * 17 - 8.4, j * 17 + 8.4, -20, 20)
        k = dims[j][0] / 10
        shoot(f"CaptainKit_{S}.png", (j * 17, 1.9 * k, 0), (j * 17 - 11 * k, 7.5 * k, -15 * k), 40)
    sc.render.resolution_x, sc.render.resolution_y = 1810, 560
    only(-5, 32, 55, 65)
    shoot("CaptainKit_Hats.png", (13, 3.6, 60), (11, 6.5, 31), 32)
    only(-5, 32, 75, 85)
    shoot("CaptainKit_Backs.png", (13, 3.3, 80), (15, 6.5, 109), 32)


if __name__ == "__main__":
    bm.clear_scene()
    shark()
    angler()
    kraken()
    dragon()
    hats()
    backs()
    export()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "CaptainKit.blend"))
    preview()
    print("DONE")
