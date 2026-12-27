# The shell and wing guardians as box-mobs (see boxlib.py): lobsters, giant isopods, rays and the hollow
# whale. Every body plan has its own joints and its own clips:
#   LobsterClips (Giant Lobster, Rock Lobster)      IsopodClips (Giant Isopod, Error Isopod)
#   StingrayClips (Orbit Ray, Giant Stingray)       TorpedoClips (Electric Ray, Pixel Ray)
#   MantaClips (Manta Ray)                          WhaleClips (Hollow Whale)
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxlib
from boxlib import *  # noqa: F401,F403

# Eyes on a box of their own cover its whole front, so boxlib's mirrored copy lands on the same spot: keep one eyelid.
_all_rects = boxlib.eye_rects


def _eye_rects_once(mob):
    seen, out = set(), []
    for e in _all_rects(mob):
        k = (e["box"], e["face"], tuple(round(v, 3) for v in e["at"]))
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out


boxlib.eye_rects = _eye_rects_once


# ================================================================ helpers
def h2(*a):
    """a fixed random number 0..1 for these values (same on both sides of the creature)"""
    return zlib.crc32(repr(a).encode()) / 2 ** 32


def edges(lead, trail):
    """a wing silhouette from its front and back edge, one number per pixel column (column 0 = the body)"""
    return ["".join("#" if a <= j <= b else "." for a, b in zip(lead, trail)) for j in range(max(trail) + 1)]


def big(mask, k=3):
    """blows every pixel of a mask up to k x k"""
    return ["".join(ch * k for ch in r) for r in mask for _ in range(k)]


def trim(rows):
    on = [k for k, r in enumerate(rows) if r.strip(".")]
    return rows[on[0]:on[-1] + 1], on[0]


def rim_map(mask):
    """how many pixels each one is from the outer edge (the body side, left of column 0, doesn't count)"""
    H, W = len(mask), len(mask[0])
    off = lambda i, j: i >= W or j < 0 or j >= H or (i >= 0 and mask[j][i] == ".")
    out = {}
    for j in range(H):
        for i in range(W):
            if off(i, j):
                continue
            for d in range(1, 5):
                if any(off(i + a, j + b) for a in range(-d, d + 1) for b in range(-d, d + 1) if abs(a) + abs(b) == d):
                    break
            out[(i, j)] = d
    return out


def wings(mask, cuts, thick, x0, y, z0, parent="Body", name="Wing"):
    """A pair of wings cut from one +X silhouette (column 0 = the body side, row 0 = the front) into hinged
    sections <name>1L, <name>1R, <name>2L ... Each section tucks one pixel under the thicker one before it."""
    rim = rim_map(mask)
    out = []
    for k in range(len(cuts) - 1):
        a, b = cuts[k] - (1 if k else 0), cuts[k + 1]
        rows, top = trim([r[a:b] for r in mask])
        solid = [j for j in range(len(mask)) if mask[j][cuts[k]] != "."]
        joint = (x0 + (cuts[k] - (0.5 if k else 0)) / PX, y, z0 + (solid[0] + solid[-1] + 1) / 2 / PX)
        at = (x0 + (a + b) / 2 / PX, y, z0 + (top + len(rows) / 2) / PX)
        for sd, m in (("L", flip(rows)), ("R", rows)):
            sg = 1 if sd == "R" else -1
            q = Box(f"{name}{k + 1}{sd}", (sg * joint[0], y, joint[2]), (sg * at[0], y, at[2]), mask=m, plane="top", thick=thick[k],
                    parent=f"{name}{k}{sd}" if k else parent)
            q.uv, q.rim = (a, top), rim
            out.append(q)
    return out


def wing_paint(c, b, fn):
    """fn(u, v, d) -> colour or (colour, True): u, v = pixel on the whole wing, d = pixels from its edge"""
    col, row = b.uv
    for j in range(c.h):
        for i in range(c.w):
            u, v = col + (c.w - 1 - i if b.name.endswith("L") else i), row + j
            if (u, v) in b.rim:
                r = fn(u, v, b.rim[(u, v)])
                bright = isinstance(r[0], tuple)
                c.put(i, j, r[0] if bright else r, bright)


def part_of(at, W, H, i, j, w, h):
    """centre of a w x h pixel patch whose top-left pixel is (i, j) on a W x H side-plane mask centred at `at`"""
    return (at[0], at[1] + (H / 2 - j - h / 2) / PX, at[2] + (i + w / 2 - W / 2) / PX)


def eye_cubes(x, y, z, parent, w=4, h=5, d=4):
    return pair("Eye", (x, y - h / PX / 2 + 0.17, z), (x, y, z), size=(w / PX, h / PX, d / PX), parent=parent)


def cube_eyes(w=4, d=4, j=1, h=3, **k):
    """eyes that wrap round the outer front corner of the two eye cubes"""
    return [Eye("EyeL", 0, j, d, h, "left", pupil_at=(0, 1), **k), Eye("EyeR", 0, j, d, h, "right", pupil_at=(0, 1), **k),
            Eye("EyeL", 0, j, w, h, "front", pupil_at=(w - w // 2, 1), **k), Eye("EyeR", 0, j, w, h, "front", pupil_at=(0, 1), **k)]


def edge_light(c, b, light=None, dark=None):
    """a lit upper edge and a dark lower edge along a cut-out silhouette"""
    on = lambda i, j: 0 <= j < c.h and 0 <= i < c.w and b.mask[j][i] != "."
    for j in range(c.h):
        for i in range(c.w):
            if on(i, j):
                if light and not on(i, j - 1):
                    c.put(i, j, light)
                elif dark and not on(i, j + 1):
                    c.put(i, j, dark)


def line(c, i0, j0, i1, j1, col, bright=False):
    n = max(abs(i1 - i0), abs(j1 - j0), 1)
    for k in range(n + 1):
        c.put(max(0, round(i0 + (i1 - i0) * k / n)), max(0, round(j0 + (j1 - j0) * k / n)), col, bright)


def along(c, k, col):
    """one line across the body at pixel k from the front, on any face that runs front to back"""
    if c.face in ("top", "bottom"):
        c.row(k, col)
    elif c.side:
        c.col(k, col)


def depth(c):
    return c.h if c.face in ("top", "bottom") else c.w


def cobble(c, cols, dark, size=14, vein=None):
    """boulder skin: big stones, lit from above, with dark gaps between them (some gaps glow)"""
    n = max(2, c.w * c.h // size)
    seeds = []
    for _ in range(n):  # the best of a few tries keeps the stones evenly spread
        tries = [(c.rnd.uniform(0, c.w), c.rnd.uniform(0, c.h)) for _ in range(6)]
        x, y = max(tries, key=lambda q: min((math.hypot(q[0] - a[0], q[1] - a[1]) for a in seeds), default=0))
        seeds.append((x, y, c.rnd.choice(cols), c.rnd.random() < 0.35))
    gap = {}
    for j in range(c.h):
        for i in range(c.w):
            ds = sorted((math.hypot(i + 0.5 - q[0], (j + 0.5 - q[1]) * 1.1), k) for k, q in enumerate(seeds))
            a, b = seeds[ds[0][1]], seeds[ds[1][1]]
            c.put(i, j, a[2])
            if ds[1][0] - ds[0][0] < 0.85:
                gap[(i, j)] = bool(vein and a[3] and b[3])
    for (i, j), hot in gap.items():
        c.put(i, j, vein if hot else dark, hot)
    for j in range(c.h):
        for i in range(c.w):
            if (i, j) not in gap:
                if (i, j - 1) in gap or j == 0:
                    c.put(i, j, mix(c.get(i, j), (255, 255, 255), 0.30))
                elif (i, j + 1) in gap:
                    c.put(i, j, mul(c.get(i, j), 0.84))


def both(pose):
    """poses written for the +X side only ("LegR") -> both sides, mirrored"""
    out = dict(pose)
    for k, v in pose.items():
        if k.endswith("R") and k[:-1] + "L" not in pose:
            out[k[:-1] + "L"] = (v[0], -v[1], -v[2])
    return out


def layered(base, pose_root):
    return add(base, pose_root[0]), pose_root[1]


# ================================================================ LOBSTERS
CRUSHER = [
    "..........#####..",
    "........########.",
    ".......##########",
    "......###########",
    "......###########",
    "#.....###########",
    "##t.t.###########",
    "#################",
    ".################",
    "..##############.",
    "....##########...",
]
CRUSHER_THUMB = [
    "...######.",
    ".#########",
    "##########",
    "###t.t.###",
    "##.......#",
]
CUTTER = [
    "..........#####...",
    ".......##########.",
    ".....#############",
    ".....#############",
    "#....#############",
    "##t.t#############",
    "##################",
    ".################.",
    "...###########....",
]
CUTTER_THUMB = [
    "....#####.",
    ".#########",
    "###t.t####",
    "##......##",
]
HAMMER_CLAW = [  # boulder fist
    "........#######..",
    "......##########.",
    "......###########",
    ".....############",
    ".....############",
    "##...############",
    "###t.############",
    "#################",
    "#################",
    "#################",
    ".###############.",
]
HAMMER_THUMB = [
    "..#######.",
    "##########",
    "##########",
    "####t.####",
    "###.....##",
]
ROSTRUM = [
    ".......##..",
    "..##.#####.",
    "###########",
    "....#######",
]
LEG = [
    "..######....",
    ".#########..",
    "###....####.",
    "#........###",
]
MOUTHPARTS = [
    "##.#.##",
    "##.#.##",
    ".#...#.",
    ".#...#.",
]
FAN = ["######"] * 6 + [".####."]
FAN_SIDE = [
    "###.....",
    "#####...",
    "######..",
    "#######.",
    "########",
    "########",
    ".#######",
    "..#####.",
    "...###..",
]
CRYSTAL_BIG = [
    "....#......",
    "....##.....",
    "...###..#..",
    "...###.##..",
    ".#.###.###.",
    ".########..",
    "..#######..",
    "..######...",
]
CRYSTAL_SIDE = [
    "..#....",
    "..##.#.",
    ".###.#.",
    "#.####.",
    "######.",
    ".####..",
]
HORN = [
    "........#..",
    "..#...###..",
    "####.#####.",
    "..#########",
]


def lobster(crusher=CRUSHER, crusher_thumb=CRUSHER_THUMB, rock=False):
    b = [
        Box("Body", (0, 2.8, 0), (0, 3.2, 0.3), (4.33, 3.0, 6.0)),
        Box("Shell", (0, 4.6, 0.3), (0, 4.85, 0.3), (2.67, 0.67, 5.33), "Body"),
        Box("Head", (0, 3.3, -2.6), (0, 3.3, -3.4), (3.33, 2.33, 2.0), "Body"),
        Box("Rostrum", (0, 4.4, -3.4), (0, 4.75, -4.9), parent="Head", mask=HORN if rock else ROSTRUM, thick=0.67, glow=(206, 130, 255) if rock else None),
        Box("Mouth", (0, 2.4, -4.2), (0, 1.95, -4.35), parent="Head", mask=MOUTHPARTS, plane="front", thick=0.67),
    ]
    b += eye_cubes(1.45, 4.85, -3.9, "Head")
    b += pair("Ant1", (1.5, 3.9, -4.1), (1.5, 3.9, -1.7), size=(0.33, 0.33, 5.0), parent="Head")
    for sd, sg in (("L", -1), ("R", 1)):
        b.append(Box("Ant2" + sd, (sg * 1.5, 3.9, 0.7), (sg * 1.5, 3.9, 3.4), (0.33, 0.33, 5.67), "Ant1" + sd))
    # arms and the two mismatched claws: the crusher (thick) on the right, the cutter (slim) on the left
    b += pair("Arm", (2.0, 2.6, -2.2), (2.5, 2.6, -3.5), size=(1.33, 1.33, 3.33), parent="Body")
    for sd, sg, m, th, thick, thin in (("R", 1, crusher, crusher_thumb, 2.67, 2.0), ("L", -1, CUTTER, CUTTER_THUMB, 1.67, 1.0)):
        W, H = len(m[0]), len(m)
        at = (sg * 2.6, 2.75, -4.7 - W / 6 + 0.33)
        b.append(Box("Claw" + sd, (sg * 2.6, 2.6, -4.8), at, parent="Arm" + sd, mask=m, thick=thick))
        w, h = len(th[0]), len(th)
        ta = part_of(at, W, H, -1, 0, w, h)
        b.append(Box("Thumb" + sd, (ta[0], ta[1] - 0.1, ta[2] + w / 6 - 0.6), ta, parent="Claw" + sd, mask=th, thick=thin))
    for k, z in enumerate((-1.3, 0.5, 2.3)):
        b += pair(f"Leg{k + 1}", (2.0, 2.2, z), (3.83, 2.53, z), mask=LEG, plane="front", thick=0.5, parent="Body")
    b += [
        Box("Tail1", (0, 3.7, 3.2), (0, 3.2, 4.4), (3.67, 2.33, 2.67), "Body"),
        Box("Tail2", (0, 3.6, 5.5), (0, 3.2, 6.6), (3.0, 2.0, 2.67), "Tail1"),
        Box("Tail3", (0, 3.5, 7.7), (0, 3.15, 8.6), (2.33, 1.67, 2.33), "Tail2"),
        Box("Fan", (0, 3.15, 9.6), (0, 3.15, 10.7), parent="Tail3", mask=FAN, plane="top", thick=0.6),
    ]
    b += pair("Fan", (0.75, 3.1, 9.6), (1.95, 3.1, 10.75), mask=FAN_SIDE, plane="top", thick=0.37, parent="Tail3")
    if rock:
        for q in b:
            if q.name == "Shell":
                q.at, q.size = (0.33, 5.0, -0.6), (4.0, 1.67, 3.67)
            elif q.name == "Tail1":
                q.at, q.size = (0.0, 3.3, 4.4), (4.33, 2.67, 2.67)
            elif q.name == "Tail3":
                q.at, q.size = (0.0, 3.2, 8.6), (2.67, 2.0, 2.33)
        b += [
            Box("Rock1", (-0.8, 4.6, 2.0), (-0.83, 5.2, 2.1), (3.33, 2.0, 2.67), "Body"),
            Box("Crystal1", (0.4, 5.7, 0.0), (0.4, 7.0, 0.0), parent="Shell", mask=CRYSTAL_BIG, thick=1.0),
            Box("Crystal2", (0.8, 5.6, 0.2), (0.9, 6.4, 0.3), parent="Shell", mask=CRYSTAL_SIDE, plane="front", thick=0.67, glow=(206, 130, 255), light=18),
            Box("Crystal3", (2.7, 4.2, -6.4), (2.7, 5.1, -6.2), parent="ClawR", mask=CRYSTAL_SIDE, thick=1.0),
        ]
        for q in b:
            q.offset = tuple(q.at[k] - q.joint[k] for k in range(3))
    return b


def paint_lobster(c, box, P):
    top, back, belly, hi = P["top"], P["back"], P["belly"], P["hi"]
    b = P["_b"][box]
    rock = P.get("rock")
    if box.startswith("Eye"):
        c.fill(P["stalk"])
        c.row(0, P["back"])
        return
    if box == "Mouth":
        c.fill(belly)
        c.rect(0, 2, c.w, 2, P["tip"])
        return
    if rock and box in ("Body", "Shell", "Rock1", "Tail1", "Tail2", "Tail3", "Head", "ClawR", "ThumbR", "ClawL", "ThumbL", "ArmL", "ArmR"):
        cobble(c, P["stones"], P["gap"], 44 if box in ("Body", "Shell", "Rock1") else 32, vein=P["vein"])
        if c.face == "bottom":
            c.fill(P["gap"])
    elif box == "Body":
        c.countershade(top, belly, 0.74)
        if c.face in ("top", "left", "right"):  # pale freckles, thicker towards the back
            for j in range(c.h):
                for i in range(c.w):
                    if h2("f", i // 2, j // 2, c.face == "top") < 0.10 and (c.face == "top" or j < c.h * 0.6):
                        c.put(i, j, hi)
        if c.side:  # the groove across the shell
            line(c, 7, 0, 4, 6, back)
            line(c, 8, 0, 5, 6, hi)
        elif c.face == "top":
            for i in range(c.w):
                j = 5 + (c.w // 2 - abs(i - c.w // 2)) // 2
                c.put(i, j, back)
                c.put(i, j + 1, hi)
    elif box == "Shell":
        c.fill(top)
        if c.face == "top":
            c.speckle(hi, 0.05)
            c.rect(c.w // 2 - 1, 7, 2, c.h - 8, back)
            c.row(6, back)
            c.row(0, hi)
    elif box == "Head":
        c.countershade(top, belly, 0.8)
        if c.face == "top":
            c.speckle(hi, 0.06)
    elif box.startswith("Tail"):
        c.countershade(top, belly, 0.68, ragged=False)
        n = depth(c)
        for k in range(0, n, 4):  # two shell rings on every box
            along(c, k, hi)
            along(c, k + 3, back)
        if c.side:
            for i in range(n):
                if i % 4 != 3:
                    c.put(i, -1, belly)
                c.put(i, -1 if i % 4 == 3 else -3, back if i % 4 == 3 else hi)
        if c.face == "top":
            c.rect(c.w // 2 - 1, 0, 2, c.h, mix(top, back, 0.4))
            for k in range(3, c.h, 4):
                c.row(k, back)
    elif box.startswith("Arm"):
        c.countershade(top, belly, 0.7)
        along(c, 0, belly)
        along(c, depth(c) - 3, back)
    elif box[:4] in ("Claw", "Thum"):
        c.fill(top)
        for j in range(c.h):  # pale blotches in clumps, not noise
            for i in range(c.w):
                if h2("c", box, i // 2, j // 2) < 0.10:
                    c.put(i, j, hi)
        thumb = box.startswith("Thumb")
        if not thumb:
            for j in range(c.h):
                for i in range(c.w):
                    if j >= c.h - 3 and i > 1:
                        c.put(i, j, belly if j >= c.h - 2 else mix(top, belly, 0.5))
        edge_light(c, b, hi, back if thumb else mix(belly, back, 0.35))
    elif box.startswith("Leg"):
        c.fill(top)
        for i in range(c.w):
            out = i if box.endswith("R") else c.w - 1 - i
            for j in range(c.h):
                if out in (3, 4):
                    c.put(i, j, belly)
                elif out > 8:
                    c.put(i, j, P["tip"])
                elif out == 8:
                    c.put(i, j, belly)
    elif box.startswith("Ant"):
        c.fill(top)
        for k in range(0, depth(c), 4):
            along(c, k, belly)
            along(c, k + 1, belly)
    elif box == "Rostrum":
        c.fill(top)
        edge_light(c, b, hi, back)
        c.rect(0, 0, 2, c.h, P["tip"])
    elif box.startswith("Crystal"):  # facets: deep at the root, almost white at the points
        for j in range(c.h):
            for i in range(c.w):
                k = j / max(1, c.h - 1) + (0.18 if (i + j // 2) % 3 == 0 else -0.05)
                c.put(i, j, P["gem"][max(0, min(3, int(k * 4)))], True)
    elif box.startswith("Fan"):
        c.fill(top)
        for i in range(1, c.w, 3):
            c.col(i, back)
        c.row(0, back)
        for j in range(c.h):
            for i in range(c.w):
                if b.mask[j][i] != "." and (j + 1 >= c.h or b.mask[j + 1][i] == "."):
                    c.put(i, j, belly)
                    c.put(i, j - 1, hi)
    if box == "Head" and c.face == "front":  # a grumpy little mouth between the mouthparts
        m = c.w // 2
        c.rect(m - 3, 4, 6, 2, P["mouth"])
        c.put(m - 4, 5, P["mouth"])
        c.put(m + 3, 5, P["mouth"])
        for i in (m - 3, m - 1, m, m + 2):
            c.put(i, 4, P["tooth"], True)
    if box[:4] in ("Claw", "Thum"):  # dark pincer tips
        for j in range(c.h):
            c.rect(0, j, 3, 1, P["tip"])


# ---------------------------------------------------------------- lobster clips
LOB = both({"Ant1R": (-1.75, 0.42, 0), "Ant2R": (0.62, 0.25, 0), "ArmR": (0.06, -0.72, 0), "ClawR": (0.02, 0.98, -0.16), "ThumbR": (0.12, 0, 0),
            "Leg1R": (0, 0.42, -0.42), "Leg2R": (0, 0.0, -0.42), "Leg3R": (0, -0.42, -0.42),
            "Tail1": (0.04, 0, 0), "Tail2": (0.10, 0, 0), "Tail3": (0.10, 0, 0), "Fan": (-0.12, 0, 0), "FanR": (-0.08, 0.18, 0)})


def steps(t, beats, swing=0.34, lift=0.36):
    """six legs in two sets of three: one set swings forward in the air while the other pushes"""
    out = {}
    for k in range(3):
        for sd, sg in (("L", -1), ("R", 1)):
            ph = TAU * beats * t + (math.pi if (k + (sd == "R")) % 2 else 0) - 0.35 * k
            out[f"Leg{k + 1}{sd}"] = (0, sg * swing * math.sin(ph), sg * lift * max(0.0, math.cos(ph)))
    return out


def lob_swim(t):
    """a proud walk: claws carried high and swaying, feelers searching, tail bobbing after the body"""
    pose = add(LOB, steps(t, 2), {
        "Head": (0.03 * s(2 * t, 0.6), 0.06 * s(t, 0.4), 0),
        "ArmL": (0.10 * s(t, 0.3), 0.08 * s(t), 0), "ArmR": (0.10 * s(t, 0.3 + math.pi), 0.08 * s(t), 0),
        "ClawL": (0.08 * s(t, -0.5), 0, 0.05 * s(t)), "ClawR": (0.08 * s(t, -0.5 + math.pi), 0, 0.05 * s(t)),
        "ThumbL": (0.10 + 0.22 * max(0, s(t, 0.2)) ** 2, 0, 0), "ThumbR": (0.08 + 0.22 * max(0, s(t, 0.2 + math.pi)) ** 2, 0, 0),
        "Ant1L": (0.14 * s(t, 0.5), 0.16 * s(t, 1.2), 0), "Ant1R": (0.14 * s(t, 2.2), 0.16 * s(t, 0.2), 0),
        "Ant2L": (0.20 * s(t, -0.6), 0.22 * s(t, 0.1), 0), "Ant2R": (0.20 * s(t, 1.1), 0.22 * s(t, -0.9), 0),
        "Tail1": (0.06 * s(2 * t, -0.3), 0.07 * s(t, -0.4), 0), "Tail2": (0.08 * s(2 * t, -1.0), 0.09 * s(t, -1.1), 0),
        "Tail3": (0.10 * s(2 * t, -1.7), 0.10 * s(t, -1.8), 0), "Fan": (0.12 * s(2 * t, -2.4), 0, 0),
        "FanL": (0.12 * s(2 * t, -2.4), 0.06 * s(2 * t, -2.8), 0), "FanR": (0.12 * s(2 * t, -2.4), -0.06 * s(2 * t, -2.8), 0),
        "Mouth": (0.12 * s(4 * t), 0, 0),
    })
    return pose, (0.08 * s(t, 0.5), 0.12 * abs(s(2 * t)), 0, 0.02 * s(2 * t, 0.8), 0.04 * s(t, 0.2), 0.05 * s(t))


def lob_chase(t):
    """flat out: legs blur, claws reach and snap in turn, feelers stream back, the tail pumps"""
    p = max(0.0, s(t, 0.6))
    q = max(0.0, s(t, 0.6 + math.pi))
    pose = add(LOB, steps(t, 2, 0.55, 0.5), {
        "Head": (0.12 + 0.05 * s(2 * t), 0.08 * s(t), 0),
        "ArmL": (0.20 + 0.18 * s(t, 0.6), 0.20 + 0.12 * s(t), 0), "ArmR": (0.20 + 0.18 * s(t, 0.6 + math.pi), -0.20 + 0.12 * s(t), 0),
        "ClawL": (0.10 + 0.14 * s(t, 0.1), 0, 0), "ClawR": (0.10 + 0.14 * s(t, 0.1 + math.pi), 0, 0),
        "ThumbL": (0.05 + 0.62 * p, 0, 0), "ThumbR": (0.05 + 0.62 * q, 0, 0),
        "Ant1L": (1.18 + 0.10 * s(2 * t), 0.18 + 0.10 * s(t), 0), "Ant1R": (1.18 + 0.10 * s(2 * t, 1), -0.18 + 0.10 * s(t), 0),
        "Ant2L": (-0.45 + 0.30 * s(2 * t, -1.0), 0.25 * s(t, -1.0), 0), "Ant2R": (-0.45 + 0.30 * s(2 * t, 0), 0.25 * s(t, -1.0), 0),
        "Tail1": (0.02 + 0.20 * s(t), 0, 0), "Tail2": (-0.02 + 0.27 * s(t, -0.7), 0, 0), "Tail3": (-0.04 + 0.31 * s(t, -1.4), 0, 0),
        "Fan": (0.35 * s(t, -2.1), 0, 0), "FanL": (0.35 * s(t, -2.1), -0.16 - 0.14 * s(t, -2.1), 0), "FanR": (0.35 * s(t, -2.1), 0.16 + 0.14 * s(t, -2.1), 0),
        "Mouth": (0.28 * s(2 * t), 0, 0),
    })
    return pose, (0.12 * s(t), 1.25 + 0.30 * s(2 * t, 1.0), 0, 0.09 + 0.05 * s(2 * t, 0.2), 0.05 * s(t), 0.07 * s(t, 0.5))


def lob_idle(t):
    """on guard: shifts its weight, tastes the water, opens and shuts one claw, then the other"""
    pose = add(LOB, {
        "Head": (0.02 * s(t), 0.14 * s(t, 0.3), 0),
        "ArmL": (0.07 * s(t), 0.05 * s(t, 1), 0), "ArmR": (0.07 * s(t, 2), 0.05 * s(t), 0), "ClawL": (0.05 * s(t, -0.6), 0, 0), "ClawR": (0.05 * s(t, 1.4), 0, 0),
        "ThumbL": (0.05 + 0.40 * max(0, s(t)) ** 3, 0, 0), "ThumbR": (0.05 + 0.40 * max(0, s(t, math.pi)) ** 3, 0, 0),
        "Ant1L": (0.12 * s(2 * t), 0.24 * s(t), 0), "Ant1R": (0.12 * s(2 * t, 1.5), 0.24 * s(t, 0.8), 0),
        "Ant2L": (0.20 * s(2 * t, -0.8), 0.24 * s(t, -0.9), 0), "Ant2R": (0.20 * s(2 * t, 0.7), 0.24 * s(t, -0.1), 0),
        "Tail1": (0.04 * s(t), 0, 0), "Tail2": (0.05 * s(t, -0.6), 0, 0), "Tail3": (0.06 * s(t, -1.2), 0, 0), "Fan": (0.10 * s(t, -1.8), 0, 0),
        "FanL": (0.10 * s(t, -1.8), -0.05 * s(t, -2), 0), "FanR": (0.10 * s(t, -1.8), 0.05 * s(t, -2), 0),
        "Leg1L": (0, 0, -0.03 * s(t)), "Leg2L": (0, 0, -0.03 * s(t)), "Leg3L": (0, 0, -0.03 * s(t)),
        "Leg1R": (0, 0, 0.03 * s(t)), "Leg2R": (0, 0, 0.03 * s(t)), "Leg3R": (0, 0, 0.03 * s(t)), "Mouth": (0.14 * s(3 * t), 0, 0),
    })
    return pose, (0.06 * s(t), 0.08 * s(t), 0, 0, 0, 0.02 * s(t))


def lob_sleep(t):
    """flat on its belly, claws folded in front like a dog's paws, feelers drooping, tail tucked"""
    b = s(t)
    pose = both({
        "Head": (0.05 + 0.02 * b, 0, 0), "ArmR": (0.33, -0.40, 0), "ClawR": (-0.30, 0.78, -0.08), "ThumbR": (-0.02 + 0.02 * b, 0, 0),
        "Ant1R": (-0.40 + 0.03 * b, 0.62, 0), "Ant2R": (0.40 + 0.05 * s(t, -1), 0.25, 0),
        "Leg1R": (0, 0.55, 0.0), "Leg2R": (0, 0.0, 0.0), "Leg3R": (0, -0.55, 0.0),
        "Tail1": (0.05 + 0.02 * b, 0, 0), "Tail2": (0.06, 0, 0), "Tail3": (0.05, 0, 0), "Fan": (-0.1, 0, 0), "FanR": (-0.1, -0.22, 0), "Mouth": (0.05 * b, 0, 0),
    })
    return pose, (0, -1.62 + 0.06 * b, 0, 0, 0, 0)


def lob_wake(t):
    a, z = lob_sleep(0), lob_idle(0)
    jolt = layered(LOB, (both({"ArmR": (0.1, 0.35, 0), "ThumbR": (0.45, 0, 0), "Ant1R": (0.5, 0, 0), "Ant2R": (-0.5, 0, 0), "Tail1": (0.3, 0, 0),
                               "Tail2": (0.45, 0, 0), "Tail3": (0.5, 0, 0), "Leg1R": (0, 0, -0.2), "Leg2R": (0, 0, -0.2), "Leg3R": (0, 0, -0.2)}), (0, 4.6, 1.0, 0.12, 0, 0)))
    # both claws thrown up and wide open, fan spread: "come closer, I dare you"
    threat = layered(LOB, (both({"Head": (0.12, 0, 0), "ArmR": (0.85, -0.30, 0), "ClawR": (0.35, -0.1, 0), "ThumbR": (0.85, 0, 0),
                                 "Ant1R": (0.05, 0.2, 0), "Ant2R": (-0.2, 0.1, 0), "Tail1": (-0.17, 0, 0), "Tail2": (-0.27, 0, 0), "Tail3": (-0.27, 0, 0),
                                 "Fan": (-0.2, 0, 0), "FanR": (-0.2, 0.42, 0), "Mouth": (0.4, 0, 0), "Leg1R": (0, 0.15, -0.35), "Leg3R": (0, 0, 0.12)}), (0, 0.9, -0.2, 0.34, 0, 0)))
    pose, root = keys(t, (0, a), (0.16, jolt, ease_out), (0.32, blend(jolt, z, 0.5)), (0.5, threat, back_out), (0.82, threat), (1, z))
    if 0.45 < t < 0.9:  # snaps both claws twice and rattles its feelers
        k = math.sin((t - 0.45) / 0.45 * math.pi)
        w = math.sin((t - 0.45) / 0.45 * TAU * 3)
        pose = add(pose, both({"ThumbR": (-0.45 * k * max(0, w), 0, 0), "ArmR": (0.08 * k * w, 0, 0), "Ant1R": (0.2 * k * w, 0, 0), "Ant2R": (0.35 * k * math.sin((t - 0.5) / 0.45 * TAU * 3), 0, 0)}))
        root = root[:5] + (0.05 * k * w,)
    return pose, root


def lob_attack(t):
    rest = layered(LOB, ({}, (0, 0, 0, 0, 0, 0)))
    coil = layered(LOB, (both({"ArmR": (0.75, 0.10, 0), "ClawR": (0.30, 0.0, 0), "ThumbR": (0.95, 0, 0), "Ant1R": (0.7, 0, 0), "Ant2R": (-0.3, 0, 0),
                               "Tail1": (0.38, 0, 0), "Tail2": (0.62, 0, 0), "Tail3": (0.68, 0, 0), "Fan": (0.4, 0, 0), "FanR": (0.4, 0.2, 0), "Head": (0.15, 0, 0),
                               "Mouth": (0.4, 0, 0)}), (0, 5.3, 2.0, 0.30, 0, 0)))
    fly = layered(LOB, (both({"ArmR": (0.45, 0.42, 0), "ClawR": (0.0, 0.05, 0), "ThumbR": (0.95, 0, 0), "Ant1R": (0.9, 0, 0), "Ant2R": (-0.2, 0, 0),
                              "Tail1": (-0.15, 0, 0), "Tail2": (-0.25, 0, 0), "Tail3": (-0.3, 0, 0), "Fan": (-0.3, 0, 0), "FanR": (-0.3, 0.35, 0),
                              "Leg1R": (0, -0.5, 0.3), "Leg2R": (0, -0.5, 0.3), "Leg3R": (0, -0.3, 0.3)}), (0, 2.4, -2.6, 0.02, 0, 0)))
    snap = layered(LOB, (both({"ArmR": (0.05, 0.50, 0), "ClawR": (-0.12, 0.18, 0), "ThumbR": (-0.16, 0, 0), "Ant1R": (-0.1, 0, 0), "Ant2R": (0.3, 0, 0),
                               "Tail1": (0.12, 0, 0), "Tail2": (0.2, 0, 0), "Tail3": (0.25, 0, 0), "Head": (-0.1, 0, 0), "FanR": (0, 0.3, 0)}), (0, 0.0, -3.3, -0.10, 0, 0)))
    pose, root = keys(t, (0, rest), (0.30, coil, ease_out), (0.36, coil), (0.45, fly, ease_in), (0.5, snap, ease_in), (0.78, snap), (1, rest))
    if 0.5 < t < 0.82:  # wrings what it caught from side to side
        k = 1 - (t - 0.5) / 0.32
        w = math.sin((t - 0.5) * TAU * 6)
        pose = add(pose, {"ArmL": (0, 0.25 * k * w, 0), "ArmR": (0, 0.25 * k * w, 0), "Tail1": (0, -0.22 * k * w, 0), "Tail2": (0, -0.28 * k * w, 0), "Tail3": (0, -0.3 * k * w, 0)})
        root = root[:4] + (0.12 * k * w, 0.08 * k * w)
    return pose, root


LOBSTER_CLIPS = ClipSet("LobsterClips", [
    ("Swim", "cycle", 1.6, lob_swim), ("Chase", "cycle", 0.6, lob_chase), ("Idle", "cycle", 3.6, lob_idle),
    ("Sleep", "cycle", 4.0, lob_sleep), ("Attack", "once", 1.0, lob_attack), ("Wake", "once", 1.4, lob_wake),
], {"Attack": 0.5})


# ================================================================ ISOPODS
ISO_LEG = [
    "..###...",
    ".#####..",
    "##..###.",
    "#.....##",
]
TELSON = [
    "..##########..",
    ".############.",
    "##############",
    "##############",
    "##############",
    "##############",
    "##.#.####.#.##",
    "#..#.#..#.#..#",
    "#....#..#....#",
]
#        name      width  height depth  z      legs
PLATES = [("Head", 5.33, 2.33, 2.67, -5.6), ("PlateA", 6.67, 2.67, 2.0, -3.8), ("PlateB", 7.67, 3.0, 2.33, -2.0), ("Body", 8.33, 3.33, 2.67, 0.1),
          ("PlateC", 8.0, 3.0, 2.33, 2.1), ("PlateD", 7.0, 2.67, 2.0, 3.9), ("PlateE", 5.67, 2.33, 1.67, 5.4)]
FLOOR = 0.9  # how high the plates sit above the ground


def isopod(error=False):
    spec = {n: (w, h, d, z) for n, w, h, d, z in PLATES}
    top = lambda n: FLOOR + spec[n][1]
    joints = {"Head": (top("Head") - 0.5, -4.6), "PlateA": (top("PlateA") - 0.5, -2.98), "PlateB": (top("PlateB") - 0.5, -1.0), "Body": (2.2, 0.1),
              "PlateC": (top("PlateC") - 0.5, 1.2), "PlateD": (top("PlateD") - 0.5, 3.1), "PlateE": (top("PlateE") - 0.5, 4.75)}
    parent = {"Head": "PlateA", "PlateA": "PlateB", "PlateB": "Body", "Body": None, "PlateC": "Body", "PlateD": "PlateC", "PlateE": "PlateD"}
    b = []
    for n, (w, h, d, z) in spec.items():
        shift = (0.0, 0.0)
        if error and n == "PlateC":
            shift = (1.33, 0.67)  # this one loaded in the wrong place
        b.append(Box(n, (0,) + joints[n], (shift[0], FLOOR + h / 2 + shift[1], z), (w, h, d), parent[n]))
        if n in ("PlateB", "Body", "PlateC", "PlateD"):
            b.append(Box("RidgeTop" if n == "Body" else "Ridge" + n[-1], (shift[0], top(n) - 0.1 + shift[1], z), (shift[0], top(n) + 0.17 + shift[1], z), (w - 2.67, 1.0, d - 0.33), n))
    b += [
        Box("Tail", (0, 2.4, 6.0), (0, 2.1, 7.2), parent="PlateE", mask=TELSON, plane="top", thick=1.0),
        Box("Jaw", (0, 1.2, -6.1), (0, 0.9, -6.6), (3.0, 0.67, 1.67), "Head"),
    ]
    b += pair("Ant1", (1.5, 1.7, -6.75), (1.5, 1.7, -4.6), size=(0.4, 0.4, 4.67), parent="Head")
    for sd, sg in (("L", -1), ("R", 1)):
        b.append(Box("Ant2" + sd, (sg * 1.5, 1.7, -2.4), (sg * 1.5, 1.7, 0.2), (0.33, 0.33, 5.33), "Ant1" + sd))
    for k, n in enumerate(("PlateA", "PlateB", "Body", "PlateC", "PlateD", "PlateE")):
        w, h, d, z = spec[n]
        x = w / 2 - 0.4
        b += pair(f"Leg{k + 1}", (x, 1.2, z), (x + 1.2, 1.4, z), mask=ISO_LEG, plane="front", thick=0.5, parent=n)
    if error:
        for q in b:
            if q.name in ("Leg4L", "Leg4R"):  # on the plate that slipped
                q.joint = (q.joint[0] + 1.33, q.joint[1] + 0.5, q.joint[2])
                q.at = (q.at[0] + 1.33, q.at[1] + 0.5, q.at[2])
                q.offset = tuple(q.at[k] - q.joint[k] for k in range(3))
        b += [
            Box("Ghost", (0, 2.9, -3.8), (-0.9, 2.55, -3.6), (6.67, 2.67, 1.33), "PlateA", glass=(40, 255, 120, 0.45)),
            Box("Sign", (0, 4.8, 0.1), (0, 5.9, 0.1), parent="RidgeTop", mask=["##...##", "###.###", ".#####.", "..###..", ".#####.", "###.###", "##...##"], plane="front", thick=0.67,
                glow=(40, 255, 120), light=16),
            Box("CapL", (-1.5, 1.7, 2.8), (-1.5, 1.7, 2.9), (0.8, 0.8, 0.8), "Ant2L", glow=(255, 40, 200)),
            Box("CapR", (1.5, 1.7, 2.8), (1.5, 1.7, 2.9), (0.8, 0.8, 0.8), "Ant2R", glow=(255, 40, 200)),
        ]
    return b


def paint_isopod(c, box, P):
    top, back, hi, belly = P["top"], P["back"], P["hi"], P["belly"]
    b = P["_b"][box]
    plate = box == "Head" or box == "Body" or box.startswith("Plate")
    if plate or box.startswith("Ridge"):
        n = depth(c)
        if c.face == "bottom":
            c.fill(belly)
            for k in range(1, n, 3):
                c.row(k, P["under"])
        elif c.face in ("front", "back"):
            c.fill(back)
            c.row(0, hi if c.face == "front" else top)
            c.row(1, top)
            c.row(-1, P["under"])
        else:
            c.fill(top)
            if c.face == "top":  # rounder: the shell darkens towards its sides
                for j in range(c.h):
                    for i in range(c.w):
                        e = min(i, c.w - 1 - i)
                        if e < 2 and box.startswith("Ridge"):
                            c.put(i, j, mix(top, back, 0.35))
            else:
                for j in range(c.h):
                    for i in range(c.w):
                        if j > c.h * 0.55:
                            c.put(i, j, mix(top, back, 0.45))
            c.speckle(mix(top, back, 0.5), 0.05, 0.3)
            along(c, 0, hi)
            along(c, 1, mix(top, hi, 0.5))
            along(c, n - 1, P["seam"])
            if c.side:  # each plate ends in a pale, rounded skirt
                for i in range(c.w):
                    c.put(i, -1, hi if 0 < i < c.w - 1 else P["seam"])
                    c.put(i, -2, mix(top, hi, 0.4) if 0 < i < c.w - 1 else P["seam"])
            if box == "Head" and c.face == "top":
                c.rect(c.w // 2 - 1, 1, 2, c.h - 2, mix(top, hi, 0.6))
        if box == "Head" and c.face == "front":
            c.fill(top)
            c.row(0, hi)
            m = c.w // 2
            c.rect(m - 2, 1, 4, 3, mix(top, back, 0.5))  # face plate between the eyes
            c.rect(m - 1, 1, 2, 4, mix(top, hi, 0.5))
            c.rect(m - 4, 5, 8, 2, P["mouth"])
            for i in range(m - 4, m + 4, 2):
                c.put(i, 5, P["tooth"], True)
    elif box == "Tail":
        c.fill(top)
        c.row(0, P["seam"])
        for i in (3, c.w - 4):
            for j in range(1, c.h):
                c.put(i, j, back)
        c.rect(c.w // 2 - 1, 1, 2, 5, hi)
        edge_light(c, b, None, hi)
        if c.face == "bottom":
            c.fill(belly)
    elif box == "Jaw":
        c.fill(P["under"])
        if c.face == "top":
            c.fill(P["mouth"])
        if c.face in ("front", "left", "right"):
            for i in range(1 if c.face == "front" else 0, c.w, 2):
                c.put(i, 0, P["tooth"], True)
    elif box.startswith("Leg"):
        c.fill(P["leg"])
        for i in range(c.w):
            out = i if box.endswith("R") else c.w - 1 - i
            for j in range(c.h):
                if out in (3,):
                    c.put(i, j, back)
                elif out > 5:
                    c.put(i, j, P["claw"])
    elif box.startswith("Ant"):
        c.fill(P["leg"])
        for k in range(1, depth(c), 3):
            along(c, k, back)
    if P.get("mark"):
        P["mark"](c, box, P)


def error_mark(c, box, P):
    """a creature that failed to load: black plates, neon edges, a missing-texture plate and stray scan lines"""
    if box in ("PlateC", "RidgeC"):  # magenta and black checks: no texture found
        for j in range(c.h):
            for i in range(c.w):
                c.put(i, j, P["g1"] if (i // 3 + j // 3) % 2 else (14, 10, 18), (i // 3 + j // 3) % 2 == 1)
        return
    if box.startswith("Plate") or box in ("Body", "Head", "Tail") or box.startswith("Ridge"):
        if c.face == "bottom" or (box == "Head" and c.face == "front"):
            return
        n = depth(c)
        if c.face in ("top", "left", "right"):
            along(c, 0, P["g2"])
        for _ in range(max(1, c.w * c.h // 45)):
            w = 2 + c.rnd.randrange(4)
            c.rect(c.rnd.randrange(c.w), c.rnd.randrange(1, max(2, c.h - 1)), w, 1, c.rnd.choice((P["g1"], P["g2"], P["g1"], P["g3"])), True)


# ---------------------------------------------------------------- isopod clips
def arch(k, r=None):
    """bends the whole shell: + = curls up, - = rears back (r = its back half, if that differs)"""
    r = k if r is None else r
    return {"PlateB": (-0.26 * k, 0, 0), "PlateA": (-0.32 * k, 0, 0), "Head": (-0.34 * k, 0, 0), "PlateC": (0.26 * r, 0, 0), "PlateD": (0.32 * r, 0, 0),
            "PlateE": (0.34 * r, 0, 0), "Tail": (0.34 * r, 0, 0)}


ISO = both({"Ant1R": (-0.62, 1.05, 0), "Ant2R": (0.55, -0.55, 0), **{f"Leg{k}R": (0, 0.36 - 0.144 * (k - 1), -0.16) for k in range(1, 7)}})
SPINE = ["Head", "PlateA", "PlateB", "PlateC", "PlateD", "PlateE", "Tail"]


def ripple(t, beats, swing, lift, wave=0.95):
    """the legs step one after another from tail to head, like a wave running along the body"""
    out = {}
    for k in range(1, 7):
        for sd, sg, off in (("L", -1, 0), ("R", 1, math.pi * 0.5)):
            ph = TAU * beats * t + wave * k + off
            out[f"Leg{k}{sd}"] = (0, sg * swing * math.sin(ph), sg * lift * max(0.0, math.cos(ph)))
    return out


def crawl(t, amp, ph=0.0, lag=0.75):
    """a slow up and down wave through the plates"""
    out = {}
    for i, n in enumerate(SPINE):
        sg = 1 if i < 3 else -1
        out[n] = (sg * amp * (0.7 + 0.1 * abs(i - 3)) * s(t, ph - lag * i), 0, 0)
    return out


def iso_swim(t):
    pose = add(ISO, ripple(t, 2, 0.42, 0.34), crawl(t, 0.07), {
        "Ant1L": (0.10 * s(t), 0.16 * s(t, 0.8), 0), "Ant1R": (0.10 * s(t, 2), 0.16 * s(t, 0.0), 0),
        "Ant2L": (0.16 * s(t, -0.9), 0.26 * s(t, -0.2), 0), "Ant2R": (0.16 * s(t, 1.1), 0.26 * s(t, -1.0), 0),
        "Head": (0, 0.10 * s(t, 0.4), 0), "PlateA": (0, 0.05 * s(t, 0), 0), "PlateD": (0, 0.05 * s(t, -1), 0), "PlateE": (0, 0.07 * s(t, -1.5), 0),
        "Jaw": (-0.10 - 0.10 * s(2 * t), 0, 0),
    })
    return pose, (0.10 * s(t), 0.12 + 0.10 * s(2 * t), 0, 0.02 * s(t, 1), 0.05 * s(t, 0.3), 0.05 * s(2 * t, 0.5))


def iso_chase(t):
    """gallops: the shell bunches up and springs out again, legs a blur, jaw chattering"""
    k = 0.5 + 0.5 * s(t)
    pose = add(ISO, ripple(t, 2, 0.70, 0.55, 1.15), arch(0.75 * k - 0.32), crawl(t, 0.08, -0.6), {
        "Ant1L": (0.10 * s(t, 1), 0.55 + 0.12 * s(t), 0), "Ant1R": (0.10 * s(t, 1), -0.55 + 0.12 * s(t), 0),
        "Ant2L": (0.35 * s(t, -0.2), -0.35, 0), "Ant2R": (0.35 * s(t, -0.2), 0.35, 0),
        "Jaw": (-0.35 - 0.30 * s(2 * t), 0, 0), "Head": (0.18, 0.08 * s(t, 0.5), 0),
    })
    return pose, (0.10 * s(t), 1.0 + 0.60 * s(t, 0.2), 0, 0.10 + 0.10 * s(t, 1.7), 0.04 * s(t), 0.10 * s(t, 0.9))


def iso_idle(t):
    pose = add(ISO, crawl(t, 0.03), {
        "Head": (0.05 * s(t, 1), 0.20 * s(t), 0), "PlateA": (0, 0.07 * s(t, -0.3), 0), "Jaw": (-0.10 - 0.10 * s(2 * t), 0, 0),
        "Ant1L": (0.12 * s(2 * t), 0.26 * s(t), 0), "Ant1R": (0.12 * s(2 * t, 1.6), 0.26 * s(t, 1), 0),
        "Ant2L": (0.18 * s(2 * t, -0.9), 0.28 * s(t, -0.9), 0), "Ant2R": (0.18 * s(2 * t, 0.7), 0.28 * s(t, 0.1), 0),
        # one tap runs down the row of feet now and then
        **{f"Leg{k}{sd}": (0, 0, sg * 0.22 * max(0.0, s(t, 0.55 * k + o)) ** 4) for k in range(1, 7) for sd, sg, o in (("L", -1, 0), ("R", 1, math.pi))},
    })
    return pose, (0, 0.07 * s(t), 0, 0, 0, 0.02 * s(t))


def curled(k=1.0, b=0.0):
    return add(both({"Ant1R": (-0.05, 0.55, 0), "Ant2R": (0.55, 0.35, 0), **{f"Leg{q}R": (0, 0, -0.75) for q in range(1, 7)}}), arch(0.85 * k, 0.55 * k), {"Jaw": (0.05, 0, 0)}), \
        (0, 1.86 + 0.08 * b, 0, 0, 0, 0)


def iso_sleep(t):
    """half rolled up like a pill bug, breathing"""
    return curled(1 + 0.045 * s(t), s(t))


def iso_wake(t):
    a, z = iso_sleep(0), iso_idle(0)
    tight = (curled(1.75)[0], (0, 3.6, 0, 0, 0, 0.12))
    burst = layered(ISO, (add(arch(-0.55), both({"Ant1R": (0.3, -0.5, 0), "Ant2R": (-0.5, 0, 0), "Jaw": (-0.6, 0, 0),
                                                 **{f"Leg{q}R": (0, 0, 0.55) for q in range(1, 7)}})), (0, 3.4, 0.4, 0, 0, 0)))
    # stands up on its back half with every front leg spread and the jaws wide
    threat = layered(ISO, (both({"PlateB": (0.38, 0, 0), "PlateA": (0.40, 0, 0), "Head": (0.05, 0, 0), "PlateC": (-0.10, 0, 0), "PlateD": (-0.14, 0, 0), "PlateE": (-0.10, 0, 0),
                                 "Jaw": (-0.85, 0, 0), "Ant1R": (-0.55, -0.35, 0), "Ant2R": (0.35, 0.3, 0), "Leg1R": (0, 0.2, 0.75), "Leg2R": (0, 0.1, 0.65), "Leg3R": (0, 0, 0.35),
                                 "Tail": (-0.2, 0, 0)}), (0, 0.65, 0.3, 0.16, 0, 0)))
    pose, root = keys(t, (0, a), (0.13, tight, ease_out), (0.27, burst, back_out), (0.38, blend(burst, z, 0.8)), (0.54, threat, back_out), (0.82, threat), (1, z))
    if 0.42 < t < 0.94:
        k = math.sin((t - 0.42) / 0.52 * math.pi)
        for q in range(1, 7):
            w = math.sin((t - 0.42) * TAU * 6 + q * 0.9)
            pose = add(pose, both({f"Leg{q}R": (0, 0.30 * k * w, 0.12 * k * w)}))
        w = math.sin((t - 0.42) * TAU * 7)
        pose = add(pose, {"Head": (0, 0.14 * k * w, 0), "Jaw": (0.22 * k * w, 0, 0), "Ant1L": (0, 0.15 * k * w, 0), "Ant1R": (0, 0.15 * k * w, 0)})
    return pose, root


def iso_attack(t):
    rest = layered(ISO, ({}, (0, 0, 0, 0, 0, 0)))
    rear = layered(ISO, (both({"PlateB": (0.42, 0, 0), "PlateA": (0.45, 0, 0), "Head": (0.20, 0, 0), "PlateC": (-0.05, 0, 0), "PlateD": (-0.1, 0, 0), "PlateE": (0.05, 0, 0),
                               "Jaw": (-0.95, 0, 0), "Ant1R": (0.2, -0.5, 0), "Ant2R": (-0.3, 0, 0), "Leg1R": (0, 0.2, 0.7), "Leg2R": (0, 0.1, 0.55), "Leg3R": (0, 0, 0.3)}), (0, 0.8, 1.6, 0.18, 0, 0)))
    pounce = layered(ISO, (both({"PlateB": (0.10, 0, 0), "PlateA": (0.12, 0, 0), "Head": (0.25, 0, 0), "PlateC": (-0.12, 0, 0), "PlateD": (-0.12, 0, 0), "PlateE": (-0.15, 0, 0), "Tail": (-0.2, 0, 0),
                                 "Jaw": (-0.95, 0, 0), "Ant1R": (0.2, -0.6, 0), "Leg1R": (0, 0.6, 0.35), "Leg2R": (0, 0.4, 0.25)}), (0, 1.4, -2.2, 0.0, 0, 0)))
    # lands on it and wraps the front half of its shell around the catch
    grab = layered(ISO, (both({"PlateB": (-0.22, 0, 0), "PlateA": (-0.34, 0, 0), "Head": (-0.36, 0, 0), "PlateC": (0.12, 0, 0), "PlateD": (0.16, 0, 0), "PlateE": (0.2, 0, 0), "Tail": (0.2, 0, 0),
                               "Jaw": (0.05, 0, 0), "Ant1R": (0.1, -0.3, 0), "Leg1R": (0, 0.7, -0.5), "Leg2R": (0, 0.5, -0.4), "Leg3R": (0, 0.2, -0.2)}), (0, 1.7, -3.0, 0.02, 0, 0)))
    pose, root = keys(t, (0, rest), (0.30, rear, ease_out), (0.35, rear), (0.45, pounce, ease_in), (0.5, grab, ease_in), (0.78, grab), (1, rest))
    if 0.5 < t < 0.85:
        k = 1 - (t - 0.5) / 0.35
        w = math.sin((t - 0.5) * TAU * 7)
        pose = add(pose, {"Head": (0.10 * k * w, 0.24 * k * w, 0), "PlateA": (0, 0.14 * k * w, 0), "PlateD": (0, -0.12 * k * w, 0), "PlateE": (0, -0.16 * k * w, 0), "Tail": (0, -0.2 * k * w, 0), "Jaw": (-0.35 * k * abs(w), 0, 0)})
        root = root[:5] + (0.08 * k * w,)
    return pose, root


ISOPOD_CLIPS = ClipSet("IsopodClips", [
    ("Swim", "cycle", 1.8, iso_swim), ("Chase", "cycle", 0.6, iso_chase), ("Idle", "cycle", 3.6, iso_idle),
    ("Sleep", "cycle", 4.2, iso_sleep), ("Attack", "once", 1.0, iso_attack), ("Wake", "once", 1.4, iso_wake),
], {"Attack": 0.5})


# ================================================================ RAYS
STING_WING = edges([0, 0, 1, 1, 2, 3, 3, 4, 5, 6, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16],
                   [27, 27, 27, 27, 26, 26, 26, 25, 25, 24, 24, 23, 23, 22, 21, 21, 20, 19, 18, 17])
PELVIC = ["###..", "####.", "#####", ".####", "..##."]
BARB = [
    "#..#..#....",
    "##.##.###..",
    "###########",
    "##.##.###..",
    "#..#..#....",
]


def stingray(orbit=False):
    b = [
        Box("Body", (0, 1.9, 0), (0, 1.9, 0.2), (5.0, 2.33, 7.67)),
        Box("Head", (0, 1.9, -3.5), (0, 1.95, -4.6), (4.0, 1.67, 2.67), "Body"),
        Box("Snout", (0, 1.95, -5.8), (0, 1.95, -6.1), (2.33, 1.0, 0.67), "Head"),
        Box("Jaw", (0, 1.2, -3.6), (0, 0.95, -4.75), (3.33, 0.67, 2.67), "Head"),
    ]
    b += eye_cubes(1.5, 3.25, -4.2, "Head")
    b += wings(STING_WING, (0, 7, 14, 20), (1.0, 0.67, 0.4), 2.17, 1.6, -4.6)
    b += pair("Pelvic", (1.5, 1.5, 3.6), (2.0, 1.5, 4.3), mask=PELVIC, plane="top", thick=0.5, parent="Body")
    b += [
        Box("Tail1", (0, 1.9, 3.9), (0, 1.9, 5.0), (1.33, 1.0, 2.67), "Body"),
        Box("Tail2", (0, 1.9, 6.1), (0, 1.9, 7.2), (1.0, 0.67, 2.67), "Tail1"),
        Box("Tail3", (0, 1.9, 8.3), (0, 1.9, 9.3), (0.67, 0.6, 2.33), "Tail2"),
        Box("Barb", (0, 1.9, 10.2), (0, 1.9, 11.8), parent="Tail3", mask=BARB, thick=0.4),
    ]
    if orbit:
        ring = ["".join("#" if 5.4 <= math.hypot(i - 11.5, j - 11.5) <= 11.9 else "." for i in range(24)) for j in range(24)]
        b += [
            Box("Hump", (0, 3.0, 1.0), (0, 4.0, 1.0), (4.0, 2.33, 4.0), "Body"),  # a little planet
            Box("Cap", (0, 5.1, 1.0), (0, 5.3, 1.0), (2.67, 0.67, 2.67), "Hump"),
            Box("Ring", (0, 4.2, 1.0), (0, 4.2, 1.0), parent="Hump", mask=ring, plane="top", thick=0.33),
            Box("Moon1", (2.5, 4.2, -1.3), (2.6, 4.3, -1.4), (1.33, 1.33, 1.33), "Ring"),
            Box("Moon2", (-2.6, 4.2, 3.2), (-2.6, 4.25, 3.3), (1.0, 1.0, 1.0), "Ring", glow=(255, 214, 110), light=16),
        ]
    else:
        b += [Box("Hump", (0, 3.0, 0.7), (0, 3.2, 0.7), (2.67, 0.67, 5.67), "Body")]
    return b


def paint_ray(c, box, P):
    top, back, belly, hi = P["top"], P["back"], P["belly"], P["hi"]
    b = P["_b"][box]
    r = c.rnd
    if box.startswith("Eye"):
        c.fill(top)
        c.row(0, back)
    elif box.startswith("Wing"):
        fn = P["wing"]
        wing_paint(c, b, lambda u, v, d: fn(P, u, v, d, c.face == "top"))
    elif box in ("Body", "Head", "Snout"):
        c.countershade(top, belly, 0.72, ragged=box == "Body")
        if box == "Body" and c.face == "bottom":  # gill slits
            for g in range(5):
                c.rect(3, 3 + g * 2, 3, 1, P["gill"])
                c.rect(c.w - 6, 3 + g * 2, 3, 1, P["gill"])
        if box == "Head" and c.side:
            c.row(-1, P["mouth"])
            for i in range(0, c.w - 2, 2):
                c.put(i, -1, P["tooth"], True)
        if box == "Head" and c.face == "front":
            c.row(-1, P["mouth"])
            for i in range(0, c.w, 2):
                c.put(i, -1, P["tooth"], True)
        if box == "Snout" and c.face == "front":
            c.put(1, 1, back)
            c.put(-2, 1, back)
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 1, 2, 3, c.h - 3, mix(P["mouth"], (255, 170, 170), 0.4))
        elif c.face in ("front", "left", "right"):
            for i in range(1, c.w, 2):
                c.put(i, 0, P["tooth"], True)
    elif box.startswith("Pelvic"):
        c.fill(top if c.face == "top" else belly)
        c.row(-1, back)
    elif box.startswith("Tail"):
        c.countershade(top, mix(top, belly, 0.4), 0.7)
        for k in range(2, depth(c), 4):
            along(c, k, back)
            along(c, k + 1, back)
    elif box == "Barb":
        c.fill(P["barb"])
        c.rect(0, 2, c.w, 1, mix(P["barb"], back, 0.35))
    elif box == "Hump":
        c.fill(top)
        if c.face == "top":
            c.speckle(back, 0.12)
            for j in range(0, c.h, 3):  # a row of thorns down the back
                c.rect(c.w // 2 - 1, j, 2, 1, hi, True)
    else:
        c.fill(top)
    if P.get("mark"):
        P["mark"](c, box, P)


def spotted(u, v, seed, cell=6, size=2):
    """0 = nothing, 1 = in a spot, 2 = in the ring around one"""
    best = 0
    for cu in (u // cell - 1, u // cell, u // cell + 1):
        for cv in (v // cell - 1, v // cell, v // cell + 1):
            if h2(seed, cu, cv) < 0.08:
                continue
            a = cu * cell + int(h2(seed, cu, cv, 1) * (cell - size))
            q = cv * cell + int(h2(seed, cu, cv, 2) * (cell - size))
            if a <= u < a + size and q <= v < q + size:
                return 1
            if a - 1 <= u <= a + size and q - 1 <= v <= q + size and not (u in (a - 1, a + size) and v in (q - 1, q + size)):
                best = 2
    return best


def sting_wing(P, u, v, d, up):
    if not up:
        return P["back"] if d == 1 else mix(P["belly"], P["top"], 0.45) if d == 2 else P["belly"]
    if d == 1:
        return P["hi"]
    k = spotted(u, v, 3)
    if k and d > 1:
        return (P["spot"], True) if k == 1 else P["back"]
    if u > 15:  # darker towards the tips
        return mix(P["top"], P["back"], 0.45)
    return P["top"]


def sting_mark(c, box, P):
    if box in ("Body", "Head") and c.face == "top" or box in ("Tail1", "Pelvic"):
        for j in range(c.h):
            for i in range(c.w):
                k = spotted(i, j, box, 6)
                if k and c.face == "top":
                    c.put(i, j, P["spot"] if k == 1 else P["back"], k == 1)


STARS = [(3, 6), (8, 9), (6, 15), (12, 13), (15, 17), (10, 20), (4, 22)]
LINKS = [(0, 1), (1, 3), (3, 4), (1, 2), (2, 5), (5, 6)]


def orbit_wing(P, u, v, d, up):
    if not up:
        return P["back"] if d <= 2 else P["belly"]
    if d == 1:
        return P["gold"]
    for a, b in STARS:
        m = abs(u - a) + abs(v - b)
        if m == 0:
            return ((255, 255, 255), True)
        if m == 1:
            return (P["gold"], True)
    for a, b in LINKS:
        (x0, y0), (x1, y1) = STARS[a], STARS[b]
        n = max(abs(x1 - x0), abs(y1 - y0))
        if any(round(x0 + (x1 - x0) * k / n) == u and round(y0 + (y1 - y0) * k / n) == v for k in range(n + 1)):
            return (mix(P["top"], P["star"], 0.55), True)
    if h2("dust", u, v) < 0.05:
        return (P["star"], True)
    return mix(P["top"], P["back"], min(1, max(0, round((u - 4 + (u + v) % 2 * 2) / 4) / 3.5)))


def orbit_mark(c, box, P):
    if box in ("Hump", "Cap"):  # a banded gas planet
        bands = (P["p1"], P["p2"], P["p3"], P["p1"], P["p2"])
        if c.face == "top":
            for j in range(c.h):
                for i in range(c.w):
                    q = int(math.hypot(i - (c.w - 1) / 2, j - (c.h - 1) / 2) / 1.6)
                    c.put(i, j, bands[(q + (box == "Hump") * 2) % 5])
        else:
            for j in range(c.h):
                c.row(j, bands[(j + (box == "Cap") * 3) % 5])
            if box == "Hump":
                c.rect(3, 2, 3, 2, P["storm"])
    elif box == "Ring":
        c.fill(P["gold"])
        for j in range(c.h):
            for i in range(c.w):
                q = math.hypot(i - (c.w - 1) / 2, j - (c.h - 1) / 2)
                if 8.2 < q < 9.4:
                    c.put(i, j, P["gold2"])
                elif q >= 11 or q < 6.6:
                    c.put(i, j, P["p2"])
    elif box.startswith("Moon"):
        c.fill(P["moon"])
        c.speckle(mul(P["moon"], 0.72), 0.25)
    elif box in ("Body", "Head") and c.face != "bottom":
        for _ in range(c.w * c.h // 22):
            c.put(c.rnd.randrange(c.w), c.rnd.randrange(max(1, round(c.h * 0.7))), c.rnd.choice((P["star"], P["gold"])), True)
    elif box.startswith("Tail") and c.face != "bottom":
        for k in range(2, depth(c), 4):
            along(c, k, P["gold"])
            along(c, k + 1, P["gold"])


# ---------------------------------------------------------------- stingray clips
def flap(t, amps, bias=(0.10, 0.06, 0.04), lag=0.95, ph=0.0, twist=0.10, turns=1):
    """a beat that starts at the body and runs out to the wing tips"""
    out = {}
    for k, a in enumerate(amps):
        p = ph - lag * k
        for sd, sg in (("L", -1), ("R", 1)):
            out[f"Wing{k + 1}{sd}"] = (twist * s(turns * t, p + math.pi / 2), 0, sg * (bias[k] + a * s(turns * t, p)))
    return out


def whip(t, amp, axis=1, lag=0.8, ph=0.0, turns=1):
    v = {}
    for k, n in enumerate(("Tail1", "Tail2", "Tail3", "Barb")):
        a = amp * (0.5 + 0.25 * k) * s(turns * t, ph - lag * k)
        v[n] = (0, a, 0) if axis == 1 else (a, 0, 0)
    return v


def halo(t, amp=0.20, turns=1):
    """the ring rolls round the planet like a slow hula hoop"""
    return {"Ring": (amp * s(turns * t), 0, amp * s(turns * t, math.pi / 2))}


def sting_swim(t):
    pose = add(flap(t, (0.20, 0.34, 0.50)), whip(t, 0.16), halo(t), {
        "Tail1": (-0.05, 0, 0), "Tail2": (-0.05 + 0.06 * s(t, -1), 0, 0), "Tail3": (0.08 * s(t, -1.8), 0, 0),
        "Head": (0.05 * s(t, 2.4), 0.07 * s(t, 0.4), 0), "Jaw": (-0.05 - 0.04 * s(t), 0, 0),
        "PelvicL": (0, 0, -0.18 * s(t, -2)), "PelvicR": (0, 0, 0.18 * s(t, -2)),
    })
    return pose, (0.08 * s(t, 1), 1.5 - 0.34 * s(t, -0.3), 0, 0.05 * s(t, 1.3), 0.03 * s(t), 0.05 * s(t, 0.7))


def sting_chase(t):
    """hard fast strokes, mouth gaping, the tail already half cocked over its back"""
    pose = add(flap(t, (0.34, 0.50, 0.62), (0.12, 0.05, 0.0), 1.0, twist=0.22), whip(t, 0.24, 1, 0.9, 0, 2), halo(t, 0.30), {
        "Tail1": (-0.42 + 0.08 * s(t), 0, 0), "Tail2": (-0.42 + 0.10 * s(t, -0.8), 0, 0), "Tail3": (-0.34 + 0.12 * s(t, -1.6), 0, 0), "Barb": (-0.25 + 0.15 * s(t, -2.2), 0, 0),
        "Head": (0.16 + 0.05 * s(2 * t), 0.08 * s(t), 0), "Jaw": (-0.42 - 0.22 * s(2 * t), 0, 0),
        "PelvicL": (0, 0, -0.35 * s(t, -2)), "PelvicR": (0, 0, 0.35 * s(t, -2)),
    })
    return pose, (0.10 * s(t, 1), 1.9 - 0.55 * s(t, -0.3), 0, 0.02 + 0.07 * s(t, 1.4), 0.04 * s(t), 0.10 * s(t, 0.7))


def sting_idle(t):
    """hovers with a soft ripple along the wings, tail swaying"""
    pose = add(flap(2 * t, (0.07, 0.12, 0.20), lag=1.2), whip(t, 0.20, 1, 0.7), halo(t, 0.16), {
        "Tail1": (-0.16, 0, 0), "Tail2": (-0.14, 0, 0), "Tail3": (-0.08, 0, 0),
        "Head": (0.05 * s(t, 1), 0.16 * s(t), 0), "Jaw": (-0.07 - 0.06 * s(2 * t), 0, 0), "PelvicL": (0, 0, -0.1 * s(2 * t, -2)), "PelvicR": (0, 0, 0.1 * s(2 * t, -2)),
    })
    return pose, (0, 1.0 + 0.16 * s(t), 0, 0.02 * s(t, 1), 0, 0.03 * s(t))


def sting_sleep(t):
    """flat in the sand; only the wing edges lift with each breath"""
    b = s(t)
    pose = add(both({"Wing1R": (0, 0, -0.10 + 0.02 * b), "Wing2R": (0, 0, 0.05 + 0.04 * s(t, -0.6)), "Wing3R": (0, 0, 0.06 + 0.07 * s(t, -1.2)), "PelvicR": (0, 0, -0.05)}), {
        "Head": (-0.05 + 0.02 * b, 0, 0), "Tail1": (0.12, 0.18, 0), "Tail2": (0.0, 0.30, 0), "Tail3": (-0.08, 0.34, 0), "Barb": (-0.04, 0.22 + 0.04 * b, 0), "Jaw": (0.03, 0, 0),
        "Ring": (0.10 + 0.03 * b, 0, 0.06 * s(t, 1.5)),
    })
    return pose, (0, -0.62 + 0.05 * b, 0, 0, 0, 0)


COCKED = {"Tail1": (-0.92, 0, 0), "Tail2": (-0.80, 0, 0), "Tail3": (-0.62, 0, 0), "Barb": (-0.35, 0, 0)}


def sting_wake(t):
    a, z = sting_sleep(0), sting_idle(0)
    jolt = (both({"Wing1R": (0, 0, -0.42), "Wing2R": (0, 0, -0.45), "Wing3R": (0, 0, -0.35), "Head": (0.25, 0, 0), "Jaw": (-0.3, 0, 0), "Tail1": (-0.3, 0, 0), "Tail2": (0.3, 0, 0), "Tail3": (0.4, 0, 0)}),
            (0, 3.6, 0.4, 0.10, 0, 0))
    # wings swept up, barb cocked over the back, mouth open
    threat = (add(both({"Wing1R": (0.10, 0, 0.42), "Wing2R": (0.08, 0, 0.36), "Wing3R": (0, 0, 0.30), "Head": (0.24, 0, 0), "Jaw": (-0.90, 0, 0), "PelvicR": (0, 0, 0.4), "Ring": (0.35, 0, 0)}), COCKED),
              (0, 2.2, -0.4, 0.24, 0, 0))
    pose, root = keys(t, (0, a), (0.17, jolt, ease_out), (0.34, blend(jolt, z, 0.6)), (0.52, threat, back_out), (0.80, threat), (1, z))
    if 0.45 < t < 0.95:  # the barb quivers, the wing edges flutter
        k = math.sin((t - 0.45) / 0.5 * math.pi)
        w, w2 = math.sin((t - 0.45) * TAU * 8), math.sin((t - 0.45) * TAU * 8 - 1.1)
        pose = add(pose, both({"Wing2R": (0, 0, 0.08 * k * w), "Wing3R": (0, 0, 0.18 * k * w2)}), {"Tail3": (0.08 * k * w, 0.10 * k * w, 0), "Barb": (0.12 * k * w2, 0.14 * k * w2, 0), "Head": (0, 0.10 * k * w, 0)})
    return pose, root


def sting_attack(t):
    rest = (both({"Wing1R": (0, 0, 0.1), "Wing2R": (0, 0, 0.06), "Wing3R": (0, 0, 0.04)}), (0, 1.0, 0, 0, 0, 0))
    coil = (add(both({"Wing1R": (0.05, 0, 0.45), "Wing2R": (0, 0, 0.40), "Wing3R": (0, 0, 0.35), "Head": (0.22, 0, 0), "Jaw": (-0.7, 0, 0)}),
                {"Tail1": (-0.70, 0, 0), "Tail2": (-0.65, 0, 0), "Tail3": (-0.2, 0, 0), "Barb": (0.35, 0, 0), "Ring": (-0.3, 0, 0)}), (0, 2.6, 1.6, 0.20, 0, 0))
    stab = (add(both({"Wing1R": (-0.1, 0, -0.34), "Wing2R": (0, 0, -0.34), "Wing3R": (0, 0, -0.1), "Head": (0.35, 0, 0), "Jaw": (-0.95, 0, 0)}),
                {"Tail1": (-0.95, 0, 0), "Tail2": (-0.80, 0, 0), "Tail3": (-0.55, 0, 0), "Barb": (0.05, 0, 0), "Ring": (0.35, 0, 0)}), (0, 2.6, -2.6, -0.42, 0, 0))
    bite = (add(both({"Wing1R": (0, 0, -0.28), "Wing2R": (0, 0, -0.42), "Wing3R": (0, 0, -0.45), "Head": (0.30, 0, 0), "Jaw": (0.05, 0, 0)}),
                {"Tail1": (-0.95, 0, 0), "Tail2": (-0.86, 0, 0), "Tail3": (-0.82, 0, 0), "Barb": (-0.62, 0, 0), "Ring": (0.1, 0, 0)}), (0, 2.3, -3.2, -0.44, 0, 0))
    pose, root = keys(t, (0, rest), (0.32, coil, ease_out), (0.37, coil), (0.46, stab, ease_in), (0.5, bite, ease_in), (0.76, bite), (1, rest))
    if 0.5 < t < 0.85:
        k = 1 - (t - 0.5) / 0.35
        w = math.sin((t - 0.5) * TAU * 7)
        pose = add(pose, both({"Wing3R": (0, 0, 0.2 * k * w)}), {"Tail2": (0.12 * k * w, 0, 0), "Tail3": (0.16 * k * w, 0, 0), "Barb": (0.2 * k * w, 0, 0), "Head": (0, 0.16 * k * w, 0)})
        root = root[:4] + (0.10 * k * w, 0.08 * k * w)
    return pose, root


STING_CLIPS = ClipSet("StingrayClips", [
    ("Swim", "cycle", 1.6, sting_swim), ("Chase", "cycle", 0.7, sting_chase), ("Idle", "cycle", 4.0, sting_idle),
    ("Sleep", "cycle", 4.2, sting_sleep), ("Attack", "once", 1.0, sting_attack), ("Wake", "once", 1.4, sting_wake),
], {"Attack": 0.5}, optional=("Ring",))


# ================================================================ TORPEDO RAYS
def disc(n, x0, a, b, z=0.0):
    """round half disc: n columns from x0, a = half width, b = half length (studs)"""
    lead, trail, mid = [], [], round(b * PX)
    for u in range(n):
        x = min(1.0, (x0 + (u + 0.5) / PX) / a)
        h = b * (1 - x ** 2.6) ** (1 / 2.2)
        lead.append(round(mid - h * PX))
        trail.append(round(mid + h * PX))
    return edges(lead, trail)


TORPEDO = disc(12, 2.3, 6.4, 4.7)
PIXEL = big(["##..", "###.", "####", "####", "##.#", "####", "###.", "###.", "##.."])
ORGAN = ["..##..", ".####.", "#####.", "######", "######", "######", "#####.", ".####.", "..##.."]
ORGAN_PIXEL = big([".#.", "###", ".#."], 2)
BOLT = [
    ".....##",
    "....##.",
    "...##..",
    "..##...",
    ".######",
    "....##.",
    "...##..",
    "..##...",
    ".##....",
    "##.....",
]
TORPEDO_FIN = [
    "......###",
    "....#####",
    "..#######",
    "#########",
    "#########",
    "#########",
    "..######.",
    "...#####.",
    ".....###.",
]
SMALL_FIN = ["...##", "..###", ".####", "#####", "#####"]


def torpedo(pixel=False):
    b = [
        Box("Body", (0, 1.9, 0), (0, 1.9, 0.0), (5.33, 2.33, 6.67)),
        Box("Head", (0, 1.9, -3.0), (0, 1.9, -4.0), (5.0, 2.0, 2.0), "Body"),
        Box("Jaw", (0, 1.1, -3.0), (0, 0.85, -4.1), (4.0, 0.67, 2.33), "Head"),
    ]
    b += eye_cubes(1.3, 3.2, -3.7, "Head")
    b += wings(PIXEL if pixel else TORPEDO, (0, 6, 12), (1.33, 0.8), 2.33, 1.6, -4.5 if pixel else -4.7)
    if pixel:
        b += pair("Organ", (3.6, 2.2, 0.0), (3.6, 2.4, 0.0), mask=ORGAN_PIXEL, plane="top", thick=0.6, glow=(255, 255, 40), parent="Wing1")
    else:
        b += pair("Organ", (3.5, 2.2, -0.6), (3.5, 2.4, -0.6), mask=ORGAN, plane="top", thick=0.6, glow=(255, 236, 60), parent="Wing1")
    for q in b:
        if q.name == "OrganL":
            q.light, q.parent = 16, "Wing1L"
        elif q.name == "OrganR":
            q.parent = "Wing1R"
    if pixel:
        b += [
            Box("Step1", (0, 3.0, 0.6), (0, 3.4, 0.6), (3.0, 1.0, 3.0), "Body"),
            Box("Step2", (0, 3.9, 0.6), (0, 4.3, 0.6), (1.0, 1.0, 1.0), "Step1"),
            Box("Tail1", (0, 1.9, 3.2), (0, 1.9, 4.1), (2.0, 2.0, 2.0), "Body"),
            Box("Tail2", (0, 1.9, 5.0), (0, 1.9, 5.7), (1.33, 1.33, 1.33), "Tail1"),
            Box("Tail3", (0, 1.9, 6.3), (0, 1.9, 6.7), (1.0, 1.0, 1.0), "Tail2"),
            Box("TailFin", (0, 1.9, 7.1), (0, 1.9, 8.0), parent="Tail3", mask=big([".#.", "##.", "###", "##.", ".#."], 2), thick=0.67),
        ]
    else:
        b += [
            Box("Tail1", (0, 1.9, 3.1), (0, 1.9, 4.2), (2.33, 1.67, 2.67), "Body"),
            Box("Tail2", (0, 1.9, 5.3), (0, 1.9, 6.1), (1.67, 1.33, 2.0), "Tail1"),
            Box("TailFin", (0, 1.9, 6.9), (0, 2.0, 8.0), parent="Tail2", mask=TORPEDO_FIN, thick=0.5),
            Box("Fin1", (0, 2.6, 4.0), (0, 3.3, 4.2), parent="Tail1", mask=SMALL_FIN, thick=0.5),
            Box("Fin2", (0, 2.4, 6.0), (0, 2.9, 6.1), parent="Tail2", mask=SMALL_FIN[1:], thick=0.4),
        ]
        for sd, sg in (("L", -1), ("R", 1)):  # bolts that jump on the organs, leaning outwards
            b.append(Box("Spark" + sd, (sg * 3.1, 2.55, -0.5), (sg * 3.9, 4.0, -0.5), parent="Organ" + sd, mask=BOLT if sg > 0 else flip(BOLT), plane="front", thick=0.4,
                         glow=(255, 252, 190)))
    return b


OCELLI = [(2, 23), (8, 20)]


def torpedo_wing(P, u, v, d, up):
    if not up:
        return P["back"] if d == 1 else P["belly"]
    if d == 1:
        return (P["volt"], True) if (u + v) % 5 == 0 else P["back"]
    for a, b in OCELLI:  # blue eye-spots with black rings
        q = math.hypot(u - a, v - b)
        if q < 1.2:
            return (P["eyespot"], True)
        if q < 2.3:
            return P["ink"]
        if q < 3.0:
            return P["hi"]
    # yellow bolts running from the electric organ to the rim
    for v0, zig in ((4, 1), (13, -1), (24, 1)):
        if u >= 5 and v == v0 + zig * ((u // 2) % 2) * 2 - (1 if u % 2 else 0) * zig + (u - 5) // 3 * (1 if v0 > 13 else -1 if v0 < 13 else 0):
            return (P["volt"], True)
    k = h2("m", (u + v) // 3, (u - v) // 3)
    return mix(P["top"], P["back"], 0.55) if k < 0.22 else P["hi"] if k > 0.9 else P["top"]


def torpedo_mark(c, box, P):
    if box in ("Body", "Head") and c.face != "bottom":
        for j in range(c.h):
            for i in range(c.w):
                e = min(i, c.w - 1 - i) if c.face == "top" else i
                k = h2("b", box, (e + j) // 3, (e - j) // 3)
                if k < 0.2 and c.get(i, j) == P["top"]:
                    c.put(i, j, mix(P["top"], P["back"], 0.55))
        if box == "Body" and c.face == "top":
            m = c.w // 2
            for a, b in ((m - 3, 9), (m + 3, 9)):
                for j in range(b - 2, b + 3):
                    for i in range(a - 2, a + 3):
                        q = math.hypot(i - a, j - b)
                        if q < 2.3:
                            c.put(i, j, P["eyespot"] if q < 1.2 else P["ink"], q < 1.2)
    elif box in ("TailFin", "Fin1", "Fin2"):
        c.fill(P["top"])
        for j in range(c.h):
            for i in range(c.w):
                if (i + j) % 5 == 0:
                    c.put(i, j, P["back"])
        edge_light(c, P["_b"][box], P["volt"], P["back"])


def bevel(col, i, j, n=3):
    """one fat arcade pixel: lit on its top left, dark on its bottom right"""
    if i % n == 0 and j % n == 0:
        return mix(col, (255, 255, 255), 0.55)
    if i % n == n - 1 or j % n == n - 1:
        return mul(col, 0.80)
    return col


def pixel_wing(P, u, v, d, up):
    U, V = u // 3, v // 3
    if not up:
        return bevel(P["belly"], u, v)
    col = P["g1"] if d <= 3 else P["top"]
    if (U, V) in ((1, 1), (2, 6), (0, 7)):
        col = P["volt"]
    if (U, V) in ((3, 2), (3, 5)):
        col = P["back"]
    return (bevel(col, u, v), True)


def pixel_mark(c, box, P):
    if box.startswith("Eye") or box.startswith("Wing") or box == "Jaw":
        return
    col = {"Body": P["top"], "Head": P["top"], "Step1": P["volt"], "Step2": P["g1"], "Tail1": P["g1"], "Tail2": P["volt"], "Tail3": P["top"], "TailFin": P["g1"]}.get(box, P["top"])
    n = 2 if box in ("TailFin", "Tail2") else 3
    for j in range(c.h):
        for i in range(c.w):
            q = col
            if box in ("Body", "Head"):
                e = min(i, c.w - 1 - i) // 3
                if c.face == "bottom" or c.face != "top" and j >= c.h - 2:
                    q = P["belly"]
                elif c.face == "top" and (e + j // 3) % 3 == 0:
                    q = P["back"]
            c.put(i, j, bevel(q, i, j, n), True)
    if box == "Head" and c.face in ("front", "left", "right"):
        c.row(-1, P["mouth"])
        for i in range(0, c.w, 2):
            c.put(i, -1, P["tooth"], True)


# ---------------------------------------------------------------- torpedo clips
def tail_beat(t, amp, turns=1, lag=0.8, ph=0.0):
    """these rays swim with a strong tail, like a shark, and only cup the edges of the disc"""
    out = {}
    for k, n in enumerate(("Tail1", "Tail2", "TailFin")):
        out[n] = (0, amp * (0.55 + 0.3 * k) * s(turns * t, ph - lag * k), 0)
    return out


def cup(a, b, ph=None, t=0.0, amp=0.0, turns=1, lag=0.8):
    out = {}
    for sd, sg in (("L", -1), ("R", 1)):
        out["Wing1" + sd] = (0, 0, sg * (a + amp * s(turns * t, ph or 0)))
        out["Wing2" + sd] = (0, 0, sg * (b + 1.5 * amp * s(turns * t, (ph or 0) - lag)))
    return out


def sparks(t, amp, beats):
    """the two bolts on the electric ray's organs jump about, never both the same way"""
    out = {}
    for sd, sg, o in (("L", -1, 0.0), ("R", 1, 2.1)):
        a, b = s(beats * t, o), s(2 * beats * t, 1.3 + o)
        out["Spark" + sd] = (amp * 0.5 * b, sg * 0.15 + amp * 1.4 * a, amp * (a + b) * 0.5)
    return out


def torp_swim(t):
    pose = add(cup(0.05, 0.05, 0, t, 0.12, 2), tail_beat(t, 0.42), {
        "Head": (0.03 * s(2 * t), 0.09 * s(t, 0.6), 0), "Jaw": (-0.05 - 0.04 * s(t), 0, 0),
    }, sparks(t, 0.28, 2))
    return pose, (0.10 * s(t, 2), 0.9 + 0.16 * s(2 * t), 0, 0.03 * s(2 * t, 1), 0.10 * s(t, 3.4), 0.07 * s(t, 0.6))


def torp_chase(t):
    """tail going like a motor, disc edges curled up, whole body crackling"""
    buzz = 0.03 * s(8 * t)
    pose = add(cup(0.16, 0.30, 0, t, 0.14, 2), tail_beat(t, 0.72, 1, 1.0), {
        "Head": (0.14 + 0.05 * s(2 * t), 0.12 * s(t, 0.6), buzz), "Jaw": (-0.45 - 0.25 * s(2 * t), 0, 0), "Wing2L": (0, 0, buzz * 2), "Wing2R": (0, 0, buzz * 2),
    }, sparks(t, 0.5, 3))
    return pose, (0.14 * s(t, 2), 1.3 + 0.24 * s(2 * t), 0, 0.02 + 0.05 * s(2 * t, 1), 0.16 * s(t, 3.4), 0.12 * s(t, 0.6) + buzz)


def torp_idle(t):
    pose = add(cup(0.02, 0.0, 0, t, 0.07, 2, 1.1), tail_beat(t, 0.22), {
        "Head": (0.04 * s(t, 1), 0.14 * s(t), 0), "Jaw": (-0.07 - 0.06 * s(2 * t), 0, 0)}, sparks(t, 0.25, 4))
    return pose, (0, 0.7 + 0.14 * s(t), 0, 0.02 * s(t, 1), 0, 0.03 * s(t))


def torp_sleep(t):
    b = s(t)
    pose = add(cup(-0.12 + 0.03 * b, 0.02 + 0.05 * s(t, -0.8)), {
        "Head": (-0.03 + 0.02 * b, 0, 0), "Tail1": (-0.07, 0.22, 0), "Tail2": (-0.05, 0.30, 0), "TailFin": (0, 0.34 + 0.05 * b, 0), "Jaw": (0.03, 0, 0)}, sparks(t, 0.10, 1))
    return pose, (0, -0.50 + 0.06 * b, 0, 0, 0, 0)


def torp_wake(t):
    a, z = torp_sleep(0), torp_idle(0)
    jolt = (add(cup(-0.45, -0.60), {"Head": (0.2, 0, 0), "Jaw": (-0.35, 0, 0), "Tail1": (0, -0.3, 0), "Tail2": (0, -0.4, 0), "TailFin": (0, -0.5, 0)}), (0, 3.0, 0.3, 0.10, 0, 0))
    charge = (add(cup(0.42, 0.62), {"Head": (0.28, 0, 0), "Jaw": (-0.95, 0, 0), "Tail1": (-0.30, 0, 0), "Tail2": (-0.30, 0, 0), "TailFin": (-0.2, 0, 0)}), (0, 2.2, -0.5, 0.34, 0, 0))
    pose, root = keys(t, (0, a), (0.17, jolt, ease_out), (0.34, blend(jolt, z, 0.6)), (0.5, charge, back_out), (0.82, charge), (1, z))
    if 0.42 < t < 0.95:  # charging up: a hard, fast shiver that keeps getting stronger
        k = min(1, (t - 0.42) / 0.3) * min(1, (0.95 - t) / 0.12)
        w, w2 = math.sin((t - 0.42) * TAU * 11), math.sin((t - 0.42) * TAU * 11 + 2)
        pose = add(pose, both({"Wing1R": (0, 0, 0.05 * k * w), "Wing2R": (0, 0, 0.15 * k * w2)}), {"Head": (0, 0.08 * k * w, 0), "Tail1": (0, 0.10 * k * w, 0), "Tail2": (0, 0.16 * k * w2, 0), "TailFin": (0, 0.25 * k * w, 0),
                          "SparkL": (0.2 * k * w, 0.6 * k * w2, 0.25 * k * w), "SparkR": (0.2 * k * w2, 0.6 * k * w, 0.25 * k * w2)})
        root = root[:5] + (0.05 * k * w2,)
    return pose, root


def torp_attack(t):
    """rears up, drops on its prey with the disc folded round it, then lets the current run"""
    rest = (cup(0.02, 0.0), (0, 0.7, 0, 0, 0, 0))
    rear = (add(cup(0.45, 0.65), {"Head": (0.25, 0, 0), "Jaw": (-0.8, 0, 0), "Tail1": (0.05, 0, 0), "Tail2": (0.15, 0, 0), "TailFin": (0.15, 0, 0)}), (0, 4.2, 1.5, 0.55, 0, 0))
    dive = (add(cup(0.10, 0.20), {"Head": (0.20, 0, 0), "Jaw": (-0.95, 0, 0), "Tail1": (-0.2, 0, 0), "Tail2": (-0.3, 0, 0), "TailFin": (-0.3, 0, 0)}), (0, 2.6, -2.2, 0.02, 0, 0))
    clamp = (add(cup(-0.50, -0.75), {"Head": (-0.12, 0, 0), "Jaw": (0.05, 0, 0), "Tail1": (-0.35, 0, 0), "Tail2": (-0.35, 0, 0), "TailFin": (-0.2, 0, 0)}), (0, 2.9, -2.9, -0.10, 0, 0))
    pose, root = keys(t, (0, rest), (0.30, rear, ease_out), (0.36, rear), (0.46, dive, ease_in), (0.5, clamp, ease_in), (0.80, clamp), (1, rest))
    if 0.5 < t < 0.86:  # zap
        k = 1 - ((t - 0.5) / 0.36) ** 2
        w, w2 = math.sin((t - 0.5) * TAU * 13), math.sin((t - 0.5) * TAU * 13 + 2)
        pose = add(pose, both({"Wing1R": (0, 0, 0.08 * k * w), "Wing2R": (0, 0, 0.20 * k * w2)}), {"Head": (0, 0.10 * k * w, 0), "Tail1": (0, 0.20 * k * w, 0), "Tail2": (0, 0.28 * k * w2, 0), "TailFin": (0, 0.45 * k * w, 0),
                          "SparkL": (0.3 * k * w, 0.7 * k * w2, 0.35 * k * w), "SparkR": (0.3 * k * w2, 0.7 * k * w, 0.35 * k * w2)})
        root = root[:4] + (0.05 * k * w, 0.10 * k * w2)
    return pose, root


TORPEDO_CLIPS = ClipSet("TorpedoClips", [
    ("Swim", "cycle", 1.3, torp_swim), ("Chase", "cycle", 0.5, torp_chase), ("Idle", "cycle", 3.4, torp_idle),
    ("Sleep", "cycle", 4.0, torp_sleep), ("Attack", "once", 1.0, torp_attack), ("Wake", "once", 1.4, torp_wake),
], {"Attack": 0.5}, optional=("SparkL", "SparkR"))


# ================================================================ MANTA
MANTA_WING = edges([0, 0, 1, 1, 2, 2, 3, 4, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 18, 20, 22],
                   [27, 26, 25, 24, 23, 22, 21, 21, 20, 20, 19, 19, 19, 19, 19, 20, 20, 21, 21, 22, 23, 24, 25])


def manta():
    b = [
        Box("Body", (0, 2.2, 0), (0, 2.2, 0.3), (5.67, 2.67, 8.0)),
        Box("Hump", (0, 3.4, 0.2), (0, 3.6, 0.2), (3.0, 0.67, 5.67), "Body"),
        Box("Head", (0, 2.3, -3.4), (0, 2.45, -4.4), (5.0, 1.67, 2.67), "Body"),
        Box("Jaw", (0, 1.65, -3.4), (0, 1.33, -4.5), (4.67, 0.8, 2.67), "Head"),
    ]
    b += eye_cubes(2.7, 2.7, -4.3, "Head", 3, 5, 4)
    for q in b[-2:]:
        q.joint = (math.copysign(2.4, q.joint[0]), 2.3, -4.3)
        q.offset = tuple(q.at[k] - q.joint[k] for k in range(3))
    b += pair("Horn1", (1.9, 2.1, -5.4), (1.9, 2.1, -6.7), size=(0.67, 1.33, 3.0), parent="Head")
    for sd, sg in (("L", -1), ("R", 1)):
        b.append(Box("Horn2" + sd, (sg * 1.9, 2.1, -7.9), (sg * 1.9, 2.1, -8.75), (0.6, 1.0, 2.0), "Horn1" + sd))
    b += wings(MANTA_WING, (0, 8, 15, 23), (1.33, 0.87, 0.5), 2.5, 2.0, -3.9)
    b += [
        Box("Dorsal", (0, 3.4, 3.3), (0, 3.9, 3.6), parent="Body", mask=["..###", ".####", "#####"], thick=0.5),
        Box("Tail1", (0, 2.2, 4.1), (0, 2.2, 5.6), (0.67, 0.67, 3.33), "Body"),
        Box("Tail2", (0, 2.2, 7.1), (0, 2.2, 8.7), (0.33, 0.33, 3.67), "Tail1"),
    ]
    return b


def manta_wing(P, u, v, d, up):
    if not up:
        if u > 18 or d == 1:
            return P["top"]
        if u > 15:
            return mix(P["belly"], P["hi"], 0.6)
        return P["spotgrey"] if h2("b", u // 2, v // 2) < 0.05 and u < 12 else P["belly"]
    # white shoulder blazes: a hook that sweeps out from the head along the front of the wing
    if u <= 11 and 4 + u * 0.45 <= v <= 10 - max(0, u - 3) * 0.12:
        return P["belly"]
    if d == 1 and v > 12:
        return P["hi"]
    if u > 19:
        return P["back"]
    if (v - u * 0.55) % 8 < 1 and u > 3 and v > 12:  # faint creases running out along the wing
        return mix(P["top"], P["hi"], 0.25)
    return P["top"]


def paint_manta(c, box, P):
    top, back, belly, hi = P["top"], P["back"], P["belly"], P["hi"]
    b = P["_b"][box]
    if box.startswith("Wing"):
        return wing_paint(c, b, lambda u, v, d: manta_wing(P, u, v, d, c.face == "top"))
    if box.startswith("Eye"):
        c.fill(top)
        c.row(0, back)
        return
    if box in ("Body", "Head"):
        c.countershade(top, belly, 0.6)
        if box == "Body" and c.face == "top":
            for j in range(c.h):
                for i in range(c.w):
                    e = min(i, c.w - 1 - i)
                    if 3 <= j <= 9 and e < 4 - max(0, 4 - j):
                        c.put(i, j, belly)
        if box == "Body" and c.face == "bottom":
            for g in range(5):
                c.rect(3, 4 + g * 2, 4, 1, P["gill"])
                c.rect(c.w - 7, 4 + g * 2, 4, 1, P["gill"])
            c.spots(P["spotgrey"], 5, 1)
        if box == "Head" and c.face in ("front", "left", "right"):
            c.fill(top)
            c.row(-1, P["mouth"])
        if box == "Head" and c.face == "bottom":
            c.fill(P["mouth"])
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 2, 2, 4, c.h - 3, mix(P["mouth"], (255, 180, 190), 0.4))
        elif c.face in ("front", "left", "right"):
            for i in range(0, c.w, 2):
                c.put(i, 0, P["tooth"], True)
    elif box.startswith("Horn"):
        c.fill(top)
        inner = c.face == ("right" if box.endswith("L") else "left")
        if inner or c.face in ("front", "back"):
            c.fill(belly)
        if c.side and not inner:
            c.row(-1, hi)
    elif box == "Hump":
        c.fill(top)
        if c.face == "top":
            c.speckle(hi, 0.05)
            c.rect(c.w // 2 - 1, 0, 2, c.h, back)
    else:
        c.fill(top)
        if box == "Dorsal":
            edge_light(c, b, hi, None)
        elif c.face == "bottom":
            c.fill(hi)


# ---------------------------------------------------------------- manta clips
HORNS = both({"Horn1R": (-0.04, -0.20, 0), "Horn2R": (-0.22, 0.75, 0)})  # rolled up, like when it cruises
SCOOP = both({"Horn1R": (-0.12, -0.50, 0.25), "Horn2R": (-0.10, 0.20, 0.2)})  # unrolled to funnel food in


def manta_tail(t, amp, ph=-1.4):
    return {"Tail1": (amp * s(t, ph), 0.5 * amp * s(t, ph + 1), 0), "Tail2": (1.5 * amp * s(t, ph - 0.9), 0.8 * amp * s(t, ph), 0)}


def manta_swim(t):
    """slow, enormous beats: the shoulders lead, the tips arrive last and curl"""
    pose = add(HORNS, flap(t, (0.30, 0.36, 0.52), (0.14, 0.08, 0.04), 0.85, twist=0.13), manta_tail(t, 0.10), {
        "Head": (0.05 * s(t, 2.2), 0.05 * s(t, 0.5), 0), "Jaw": (-0.10 - 0.05 * s(t), 0, 0),
        "Horn1L": (0.06 * s(t, 1), 0, 0), "Horn1R": (0.06 * s(t, 1), 0, 0), "Horn2L": (0.10 * s(t, 0.2), 0, 0), "Horn2R": (0.10 * s(t, 0.2), 0, 0),
    })
    return pose, (0, 2.6 - 0.75 * s(t, -0.35), 0, 0.06 * s(t, 1.2), 0, 0.04 * s(t, 0.4))


def manta_chase(t):
    """power strokes with the mouth wide open and the horns spread to scoop you in"""
    pose = add(SCOOP, flap(t, (0.46, 0.50, 0.62), (0.12, 0.05, 0.0), 0.95, twist=0.26), manta_tail(t, 0.24), {
        "Head": (0.16 + 0.06 * s(t, 2.2), 0.05 * s(t), 0), "Jaw": (-0.72 - 0.16 * s(2 * t), 0, 0),
        "Horn1L": (0.12 * s(2 * t), -0.10 * s(2 * t), 0), "Horn1R": (0.12 * s(2 * t), 0.10 * s(2 * t), 0), "Horn2L": (0.18 * s(2 * t, -1), 0, 0), "Horn2R": (0.18 * s(2 * t, -1), 0, 0),
    })
    return pose, (0.10 * s(t), 3.0 - 1.05 * s(t, -0.35), 0, 0.02 + 0.10 * s(t, 1.3), 0.03 * s(t), 0.13 * s(t, 0.5))


def manta_idle(t):
    pose = add(HORNS, flap(t, (0.12, 0.17, 0.26), (0.14, 0.08, 0.05), 0.9, twist=0.06), manta_tail(t, 0.08), {
        "Head": (0.04 * s(t, 1), 0.12 * s(t, 0.3), 0), "Jaw": (-0.12 - 0.08 * s(t, 1), 0, 0),
        "Horn1L": (0.05 * s(2 * t), 0, 0), "Horn1R": (0.05 * s(2 * t, 1), 0, 0),
        "Horn2L": (0.35 * max(0, s(t)) ** 2, 0, 0), "Horn2R": (0.35 * max(0, s(t, math.pi)) ** 2, 0, 0),
    })
    return pose, (0, 1.9 - 0.25 * s(t, -0.3), 0, 0.02 * s(t, 1), 0, 0.03 * s(t))


def manta_sleep(t):
    b = s(t)
    pose = add(both({"Horn1R": (-0.02, 0.05, 0), "Horn2R": (-0.10, 0.70, 0), "Wing1R": (0, 0, -0.13 + 0.02 * b), "Wing2R": (0, 0, 0.03 + 0.04 * s(t, -0.6)), "Wing3R": (0, 0, 0.08 + 0.07 * s(t, -1.2))}), {
        "Head": (0.0 + 0.02 * b, 0, 0), "Jaw": (0.02, 0, 0), "Tail1": (0.22, 0.20, 0), "Tail2": (-0.05, 0.35, 0)})
    return pose, (0, -0.80 + 0.07 * b, 0, 0, 0, 0)


def manta_wake(t):
    """bursts off the sand and hangs there, wings high and white belly shown"""
    a, z = manta_sleep(0), manta_idle(0)
    push = (add(HORNS, both({"Wing1R": (-0.1, 0, -0.42), "Wing2R": (0, 0, -0.40), "Wing3R": (0, 0, -0.30)}), {"Head": (0.2, 0, 0), "Jaw": (-0.3, 0, 0), "Tail1": (0.3, 0, 0), "Tail2": (0.4, 0, 0)}), (0, 4.6, 0.4, 0.18, 0, 0))
    show = (add(SCOOP, both({"Wing1R": (0.1, 0, 0.46), "Wing2R": (0.1, 0, 0.42), "Wing3R": (0, 0, 0.40)}), {"Head": (0.25, 0, 0), "Jaw": (-0.95, 0, 0), "Tail1": (0.05, 0, 0), "Tail2": (0.18, 0, 0)}), (0, 4.4, -0.4, 0.52, 0, 0))
    pose, root = keys(t, (0, a), (0.20, push, ease_out), (0.32, push), (0.52, show, back_out), (0.80, show), (1, z))
    if 0.46 < t < 0.95:
        k = math.sin((t - 0.46) / 0.49 * math.pi)
        w = math.sin((t - 0.46) * TAU * 5.5)
        pose = add(pose, both({"Wing2R": (0, 0, 0.06 * k * w), "Wing3R": (0, 0, 0.16 * k * math.sin((t - 0.46) * TAU * 5.5 - 1.1)), "Horn1R": (0, 0.14 * k * w, 0)}), {"Head": (0, 0.10 * k * w, 0), "Tail2": (0.2 * k * w, 0, 0)})
        root = root[:5] + (0.05 * k * w,)
    return pose, root


def manta_attack(t):
    """climbs, then swoops down with its mouth open and wraps its wings round the catch"""
    rest = (add(HORNS, both({"Wing1R": (0, 0, 0.14), "Wing2R": (0, 0, 0.08), "Wing3R": (0, 0, 0.05)})), (0, 1.9, 0, 0, 0, 0))
    climb = (add(SCOOP, both({"Wing1R": (0.1, 0, 0.55), "Wing2R": (0, 0, 0.50), "Wing3R": (0, 0, 0.45)}), {"Head": (0.28, 0, 0), "Jaw": (-0.85, 0, 0), "Tail1": (0.3, 0, 0), "Tail2": (0.4, 0, 0)}), (0, 5.0, 1.8, 0.36, 0, 0))
    swoop = (add(SCOOP, both({"Wing1R": (-0.2, 0, -0.10), "Wing2R": (0, 0, 0.15), "Wing3R": (0, 0, 0.35)}), {"Head": (0.32, 0, 0), "Jaw": (-1.0, 0, 0), "Tail1": (-0.3, 0, 0), "Tail2": (-0.3, 0, 0)}), (0, 3.4, -2.6, -0.24, 0, 0))
    gulp = (add(both({"Horn1R": (-0.45, 0.45, 0), "Horn2R": (-0.7, 0.5, 0), "Wing1R": (0, 0, -0.34), "Wing2R": (0, 0, -0.40), "Wing3R": (0, 0, -0.42)}), {"Head": (-0.10, 0, 0), "Jaw": (0.06, 0, 0), "Tail1": (-0.35, 0, 0), "Tail2": (-0.3, 0, 0)}), (0, 3.8, -3.4, -0.12, 0, 0))
    pose, root = keys(t, (0, rest), (0.31, climb, ease_out), (0.36, climb), (0.46, swoop, ease_in), (0.5, gulp, ease_in), (0.76, gulp), (1, rest))
    if 0.5 < t < 0.85:
        k = 1 - (t - 0.5) / 0.35
        w = math.sin((t - 0.5) * TAU * 5)
        pose = add(pose, both({"Wing3R": (0, 0, 0.15 * k * w)}), {"Head": (0, 0.22 * k * w, 0.08 * k * w), "Tail1": (0, -0.2 * k * w, 0), "Tail2": (0, -0.3 * k * w, 0)})
        root = root[:4] + (0.10 * k * w, 0.10 * k * w)
    return pose, root


MANTA_CLIPS = ClipSet("MantaClips", [
    ("Swim", "cycle", 2.6, manta_swim), ("Chase", "cycle", 0.95, manta_chase), ("Idle", "cycle", 4.2, manta_idle),
    ("Sleep", "cycle", 4.6, manta_sleep), ("Attack", "once", 1.0, manta_attack), ("Wake", "once", 1.4, manta_wake),
], {"Attack": 0.5})


# ================================================================ HOLLOW WHALE
def hoop(w, h, t=2):
    """a rib: a rounded hoop you can see through"""
    def inside(i, j, a, b):
        return abs((i + 0.5 - w / 2) / a) ** 2.8 + abs((j + 0.5 - h / 2) / b) ** 2.8 <= 1
    return ["".join("#" if inside(i, j, w / 2, h / 2) and not inside(i, j, w / 2 - t, h / 2 - t) else "." for i in range(w)) for j in range(h)]


FLUKE = edges([0, 0, 0, 1, 1, 2, 2, 3, 4, 5, 6, 7, 8, 10, 12], [7, 8, 9, 9, 9, 9, 10, 10, 10, 11, 11, 12, 12, 13, 13])
FLIPPER = [
    "#####............",
    "###########......",
    "####..#######....",
    "###############..",
    "..####..########.",
    ".....############",
    "........#######..",
]
SPOUT = [
    ".###...###.",
    "##.##.##.##",
    "#...###...#",
    ".....#.....",
    "....##.....",
    ".....##....",
    "....###....",
]
KEEL = ["#...#...#...#...#...#...#...#", "#..##..##..##..##..##..##..##", "#############################"]
RIBS = [("Rib1", 23, 18, -3.8), ("Rib2", 26, 19, -1.1), ("Rib3", 25, 19, 1.6), ("Rib4", 21, 17, 4.3)]


def whale():
    b = [
        Box("Body", (0, 5.0, 0), (0, 6.6, 0.3), (5.33, 1.67, 10.67)),  # what is left of its back
        Box("Keel", (0, 7.4, 0.3), (0, 7.7, 0.3), parent="Body", mask=KEEL, thick=1.0),
        Box("Head", (0, 6.0, -4.6), (0, 5.2, -7.7), (6.33, 4.33, 6.67), "Body"),
        Box("Snout", (0, 5.5, -10.9), (0, 5.55, -12.4), (4.67, 2.67, 3.67), "Head"),
        Box("Tip", (0, 5.5, -14.0), (0, 5.45, -14.4), (3.0, 1.67, 1.33), "Snout"),
        Box("Baleen", (0, 3.3, -8.0), (0, 2.9, -9.4), (4.0, 2.67, 9.0), "Head"),
        Box("Jaw", (0, 3.05, -4.8), (0, 2.2, -8.1), (7.0, 1.8, 7.33), "Head"),
        Box("JawTip", (0, 2.0, -11.5), (0, 2.1, -13.0), (5.0, 1.33, 3.67), "Jaw"),
        Box("Sternum", (0, 1.4, -3.8), (0, 1.15, 0.3), (1.67, 0.8, 9.33), "Rib1"),
        Box("Core", (0, 5.8, 0.4), (0, 4.5, 0.4), (2.67, 2.67, 3.0), "Body", glow=(150, 214, 255), light=24),
        Box("Spout", (0, 7.3, -6.6), (0, 8.4, -6.6), parent="Head", mask=SPOUT, plane="front", thick=0.67, glass=(200, 230, 255, 0.35)),
    ]
    for n, w, h, z in RIBS:
        b.append(Box(n, (0, 6.8, z), (0, 7.1 - h / 6, z), parent="Body", mask=hoop(w, h), plane="front", thick=1.0))
    b += pair("Pec", (3.5, 3.6, -3.8), (6.1, 3.5, -3.0), mask=FLIPPER, plane="top", thick=0.67, parent="Rib1")
    b += [
        Box("Tail1", (0, 6.0, 5.2), (0, 5.6, 7.3), (4.67, 3.33, 4.67), "Body"),
        Box("Tail2", (0, 5.9, 9.3), (0, 5.75, 11.0), (3.33, 2.33, 4.0), "Tail1"),
        Box("Tail3", (0, 5.8, 12.6), (0, 5.8, 13.9), (2.0, 1.67, 3.0), "Tail2"),
    ]
    b += pair("Fluke", (0.3, 5.8, 14.9), (2.67, 5.8, 16.2), mask=FLUKE, plane="top", thick=0.67, parent="Tail3")
    return b


def crack(c, i, j, n, col):
    """a jagged crack running down from (i, j)"""
    for k in range(n):
        c.put(max(0, min(c.w - 1, i)), min(c.h - 1, j + k), col)
        i += c.rnd.choice((-1, 0, 1))


def paint_whale(c, box, P):
    top, back, hi, void, shade = P["top"], P["back"], P["hi"], P["void"], P["shade"]
    b = P["_b"][box]
    if box == "Baleen":
        c.fill(P["baleen"])
        if c.face in ("left", "right", "front"):
            c.stripes(P["baleen2"], 2, 1)
            c.row(-1, P["baleen"])
        return
    if box.startswith("Rib") or box == "Sternum":  # bare bone: light along the outside, darker across the face
        c.fill(P["bone"])
        if b.mask:
            on = lambda i, j: 0 <= i < c.w and 0 <= j < c.h and b.mask[j][i] != "."
            for j in range(c.h):
                for i in range(c.w):
                    if not on(i, j):
                        continue
                    inward = (1 if i < c.w / 2 else -1, 1 if j < c.h / 2 else -1)
                    if not on(i + inward[0], j) and 2 <= j < c.h - 2 or not on(i, j + inward[1]) and 2 <= i < c.w - 2:
                        c.put(i, j, P["bone3"])
                    elif on(i - inward[0], j) and on(i, j - inward[1]):
                        c.put(i, j, P["bone2"])
        return
    if box in ("Body", "Head", "Snout", "Tip"):
        c.countershade(top, back, 0.7)
    else:
        c.fill(top)
    if c.face == "top" and not b.mask:
        c.fill(hi if box in ("Head", "Snout", "Tip", "Body") else top)
    if box == "Body":
        if c.side:  # the skin ends in torn edges above the ribs
            for i in range(c.w):
                c.put(i, -1, void)
                if h2("torn", i // 2) < 0.5:
                    c.put(i, -2, void)
        elif c.face == "bottom":
            c.fill(void)
        elif c.face == "top":
            for a, q in ((1, 6), (c.w - 4, 15), (2, 24)):  # holes worn right through
                c.rect(a, q, 3, 2, void)
                c.put(a + 1, q + 2, void)
    elif box == "Head":
        if c.side:
            c.row(-1, void)
            for i in range(c.w):  # the lip rises towards the snout and droops under the eye
                c.put(i, c.h - 2 - (1 if i < 6 else 0), shade)
            crack(c, 16, 0, 5, void)
        elif c.face == "top":
            m = c.w // 2
            for a in (m - 2, m + 1):
                c.rect(a, 10, 1, 3, void)  # blowholes
            c.col(m, back)
            crack(c, 3, 4, 9, void)
            crack(c, c.w - 5, 12, 8, void)
        elif c.face == "bottom":
            c.fill(void)
        elif c.face == "back":
            c.rect(3, 3, c.w - 6, c.h - 6, void)
    elif box in ("Snout", "Tip"):
        if c.face == "bottom":
            c.fill(void)
        elif c.face != "top":
            c.row(-1, void)
            for i in range(1, c.w, 3):  # bumps along the lip
                c.put(i, c.h // 2, shade)
        else:
            for j in range(1, c.h, 3):
                c.put(c.w // 2, j, shade)
                c.put(1, j + 1, shade)
                c.put(c.w - 2, j + 1, shade)
    elif box in ("Jaw", "JawTip"):
        if c.face == "top":
            c.fill(void)
            c.rect(c.w // 2 - 3, 2, 6, c.h - 3, shade)
        elif c.face == "bottom":
            c.stripes(shade, 3, 1, start=1)
        else:  # throat grooves
            c.row(0, hi)
            c.row(2, shade)
            c.row(4, shade)
    elif box in ("Tail1", "Tail2", "Tail3"):
        if c.side:  # gaps between the bones, closing towards the flukes
            for k in range(1, c.w - 2, 4):
                n = 3 if box == "Tail1" else 2
                c.rect(k, 3, 2 if box == "Tail1" else 1, c.h - 2 - n + (1 if box == "Tail1" else 0), void if box != "Tail3" else shade)
            c.row(-1, back)
        elif c.face == "front":
            c.rect(2, 2, c.w - 4, c.h - 4, void)
        elif c.face == "top":
            for k in range(1, c.h, 4):
                c.rect(c.w // 2 - 1, k, 2, 2, hi)
                c.row(k + 2, back)
        elif c.face == "bottom":
            c.fill(back)
            c.stripes(void, 4, 2, start=1, vertical=False)
    elif box.startswith("Fluke") or box.startswith("Pec"):
        for j in range(c.h):
            for i in range(c.w):
                if b.mask[j][i] == ".":
                    continue
                if j == c.h - 1 or b.mask[j + 1][i] == ".":
                    c.put(i, j, shade)
                elif j == 0 or b.mask[j - 1][i] == ".":
                    c.put(i, j, hi)
                elif (i + j // 2) % 5 == 0:
                    c.put(i, j, back)
    elif box == "Keel":
        c.fill(hi)
        c.row(-1, back)


# ---------------------------------------------------------------- whale clips (whales beat their flukes up and down)
WHALE = both({"PecR": (0, -0.28, -0.42), "FlukeR": (0, 0, 0.06)})


def stroke(t, a, ph=0.0, lag=0.75, turns=1):
    out = {}
    for k, (n, g) in enumerate((("Tail1", 0.45), ("Tail2", 0.65), ("Tail3", 0.85))):
        out[n] = (a * g * s(turns * t, ph - lag * k), 0, 0)
    for sd, sg in (("L", -1), ("R", 1)):  # the flukes bend against the water, tips last
        out["Fluke" + sd] = (1.25 * a * s(turns * t, ph - lag * 3), 0, sg * 0.45 * a * s(turns * t, ph - lag * 3 - 1.2))
    return out


def rattle(t, a, turns=1, lag=0.8):
    return {f"Rib{k + 1}": (a * s(turns * t, -lag * k), 0, 0) for k in range(4)}


def whale_swim(t):
    pose = add(WHALE, stroke(t, 0.40), rattle(t, 0.025), {
        "Head": (-0.05 * s(t, 1.0), 0.03 * s(t, 0.3), 0), "Jaw": (-0.05 - 0.04 * s(t, 1.6), 0, 0), "Core": (0.10 * s(t, 0.4), 0, 0.08 * s(t, 1)),
        "PecL": (0.10 * s(t, 0.6), 0.10 * s(t, 0.2), -0.16 * s(t, -0.2)), "PecR": (0.10 * s(t, 0.6), -0.10 * s(t, 0.2), 0.16 * s(t, -0.2)), "Spout": (0.06 * s(2 * t), 0, 0.05 * s(t)),
    })
    return pose, (0, 1.2 + 0.55 * s(t, 0.7), 0, 0.055 * s(t, 2.0), 0.02 * s(t), 0.03 * s(t, 0.5))


def whale_chase(t):
    """heaves itself after you: huge strokes, plunging head, mouth open"""
    pose = add(WHALE, stroke(t, 0.72, lag=0.8), rattle(t, 0.05, 2), {
        "Head": (0.10 - 0.10 * s(t, 1.0), 0.03 * s(t), 0), "Jaw": (-0.36 - 0.14 * s(t, 0.4), 0, 0), "Core": (0.25 * s(t, 0.4), 0, 0.15 * s(t, 1)),
        "PecL": (0.15 * s(t, 0.6), 0.35, 0.10 - 0.28 * s(t, -0.2)), "PecR": (0.15 * s(t, 0.6), -0.35, -0.10 + 0.28 * s(t, -0.2)), "Spout": (0.25 + 0.10 * s(2 * t), 0, 0.10 * s(t)),
    })
    return pose, (0.10 * s(t), 3.2 + 1.0 * s(t, 0.7), 0, 0.12 * s(t, 2.1), 0.02 * s(t), 0.05 * s(t, 0.5))


def whale_idle(t):
    pose = add(WHALE, stroke(t, 0.18), rattle(t, 0.02), {
        "Head": (0.03 * s(t, 1), 0.08 * s(t), 0), "Jaw": (-0.06 - 0.05 * s(t, 1), 0, 0), "Core": (0.08 * s(t), 0, 0.08 * s(t, 1.5)),
        "PecL": (0, 0.06 * s(t), -0.12 * s(t)), "PecR": (0, -0.06 * s(t), 0.12 * s(t)), "Spout": (0.04 * s(2 * t), 0, 0.06 * s(t))})
    return pose, (0, 0.9 + 0.30 * s(t), 0, 0.02 * s(t, 1), 0, 0.02 * s(t))


def whale_sleep(t):
    b = s(t)
    pose = both({"Tail1": (0.18 + 0.01 * b, 0.10, 0), "Tail2": (0.14, 0.14, 0), "Tail3": (0.02, 0.14, 0), "FlukeR": (-0.30, 0, -0.04), "PecR": (0, -0.35, -0.54 + 0.03 * b),
                 "Head": (0.0 + 0.012 * b, 0, 0), "Jaw": (-0.02 - 0.02 * b, 0, 0), "Core": (0.05 * b, 0, 0.05 * s(t, 1)), "Spout": (0.04 * b, 0, 0)})
    return add(pose, rattle(t, 0.02, 1, 0.3)), (0, -0.38 + 0.10 * b, 0, 0, 0, 0.0)


def whale_wake(t):
    """breaches: rears out of the sand with its flippers thrown out, hangs, then comes down hard"""
    a, z = whale_sleep(0), whale_idle(0)
    crouch = (add(WHALE, {"Head": (-0.12, 0, 0), "Tail1": (-0.10, 0, 0), "Tail2": (-0.16, 0, 0), "Tail3": (-0.2, 0, 0), "FlukeL": (-0.4, 0, 0), "FlukeR": (-0.4, 0, 0), "Jaw": (-0.03, 0, 0)}), (0, 0.8, 0.8, -0.05, 0, 0))
    leap = (add(WHALE, both({"Head": (0.20, 0, 0), "Jaw": (-0.72, 0, 0), "Tail1": (0.12, 0, 0), "Tail2": (0.16, 0, 0), "Tail3": (0.2, 0, 0), "FlukeR": (0.5, 0, 0), "PecR": (0, 0.35, 0.85),
                             "Core": (0.4, 0, 0), "Spout": (0.3, 0, 0)})), (0, 9.0, -0.6, 0.62, 0, 0))
    slam = (add(WHALE, both({"Head": (-0.06, 0, 0), "Jaw": (-0.15, 0, 0), "Tail1": (-0.16, 0, 0), "Tail2": (-0.2, 0, 0), "Tail3": (-0.25, 0, 0), "FlukeR": (-0.5, 0, 0), "PecR": (0, 0.1, 0.35), "Core": (-0.3, 0, 0)})), (0, 1.2, -0.8, -0.04, 0, 0))
    pose, root = keys(t, (0, a), (0.14, crouch, ease_out), (0.40, leap, ease_out), (0.58, leap), (0.74, slam, ease_in), (1, z))
    if 0.30 < t < 0.62:
        k = math.sin((t - 0.30) / 0.32 * math.pi)
        w = math.sin((t - 0.30) * TAU * 7)
        pose = add(pose, {"Head": (0, 0.05 * k * w, 0), "Jaw": (0.08 * k * w, 0, 0)}, {f"Rib{q + 1}": (0.05 * k * math.sin((t - 0.3) * TAU * 8 - q), 0, 0) for q in range(4)})
        root = root[:5] + (0.04 * k * w,)
    return pose, root


def whale_attack(t):
    rest = layered(WHALE, ({}, (0, 0.9, 0, 0, 0, 0)))
    gape = (add(WHALE, both({"Head": (0.26, 0, 0), "Jaw": (-0.90, 0, 0), "Tail1": (0.22, 0, 0), "Tail2": (0.28, 0, 0), "Tail3": (0.3, 0, 0), "FlukeR": (0.45, 0, 0), "PecR": (0, 0.2, 0.55), "Core": (0.3, 0, 0), "Spout": (0.2, 0, 0)})),
            (0, 5.0, 2.2, 0.20, 0, 0))
    lunge = (add(WHALE, both({"Head": (0.20, 0, 0), "Jaw": (-0.95, 0, 0), "Tail1": (-0.2, 0, 0), "Tail2": (-0.28, 0, 0), "Tail3": (-0.3, 0, 0), "FlukeR": (-0.5, 0, 0), "PecR": (0, -0.5, 0.1), "Core": (-0.2, 0, 0)})), (0, 2.6, -2.6, 0.02, 0, 0))
    chomp = (add(WHALE, both({"Head": (-0.08, 0, 0), "Jaw": (0.03, 0, 0), "Tail1": (-0.10, 0, 0), "Tail2": (-0.05, 0, 0), "Tail3": (0.1, 0, 0), "FlukeR": (0.2, 0, 0), "PecR": (0, -0.45, 0.0), "Core": (-0.4, 0, 0)})), (0, 1.6, -3.6, -0.06, 0, 0))
    pose, root = keys(t, (0, rest), (0.32, gape, ease_out), (0.37, gape), (0.46, lunge, ease_in), (0.5, chomp, ease_in), (0.78, chomp), (1, rest))
    if 0.5 < t < 0.88:
        k = 1 - (t - 0.5) / 0.38
        w = math.sin((t - 0.5) * TAU * 4.5)
        pose = add(pose, {"Head": (0, 0.16 * k * w, 0.05 * k * w), "Tail1": (0, -0.12 * k * w, 0), "Tail2": (0, -0.16 * k * w, 0), "Tail3": (0, -0.16 * k * w, 0)}, {f"Rib{q + 1}": (0.05 * k * math.sin((t - 0.5) * TAU * 8 - q), 0, 0) for q in range(4)})
        root = root[:5] + (0.05 * k * w,)
    return pose, root


WHALE_CLIPS = ClipSet("WhaleClips", [
    ("Swim", "cycle", 3.2, whale_swim), ("Chase", "cycle", 1.2, whale_chase), ("Idle", "cycle", 4.8, whale_idle),
    ("Sleep", "cycle", 5.2, whale_sleep), ("Attack", "once", 1.0, whale_attack), ("Wake", "once", 1.4, whale_wake),
], {"Attack": 0.5})


# ================================================================ colours
IVORY = (255, 252, 236)
COMMON = {"mouth": (120, 22, 36), "tooth": IVORY, "gill": (120, 96, 100)}
KEY = {"t": "tooth"}


def pal(top, back, belly, hi, **kw):
    return {**COMMON, "top": top, "back": back, "belly": belly, "hi": hi, **kw}


P_LOBSTER = pal((206, 44, 34), (128, 20, 24), (255, 164, 112), (244, 98, 54), tip=(66, 16, 22), stalk=(244, 98, 54), lid=(206, 44, 34))
P_ROCK = pal((138, 126, 142), (88, 76, 94), (176, 160, 178), (206, 194, 210), tip=(58, 48, 66), stalk=(110, 98, 116), lid=(110, 98, 116), rock=True,
             stones=((150, 140, 158), (136, 126, 146), (166, 156, 170)), gap=(90, 78, 106), vein=(206, 130, 255), mouth=(110, 40, 160), gem=((250, 232, 255), (224, 160, 255), (176, 92, 240), (112, 44, 176)))
P_ISOPOD = pal((188, 176, 204), (136, 124, 158), (226, 206, 206), (236, 230, 246), seam=(98, 86, 122), under=(206, 172, 176), leg=(226, 196, 190), claw=(120, 96, 120), lid=(150, 138, 172))
P_ERROR = pal((44, 38, 54), (24, 20, 32), (20, 16, 26), (110, 30, 100), seam=(8, 6, 12), under=(255, 40, 200), leg=(40, 255, 120), claw=(255, 40, 200), lid=(70, 24, 70), mouth=(255, 40, 200),
              tooth=(230, 255, 240), g1=(255, 40, 200), g2=(40, 255, 120), g3=(240, 255, 250), mark=error_mark)
P_STING = pal((146, 104, 62), (74, 48, 34), (250, 238, 212), (228, 184, 118), wing=sting_wing, mark=sting_mark, spot=(70, 190, 255), barb=(255, 244, 214), lid=(112, 84, 58))
P_ORBIT = pal((88, 74, 168), (44, 32, 104), (222, 210, 255), (150, 132, 226), wing=orbit_wing, mark=orbit_mark, gold=(255, 204, 92), gold2=(224, 150, 56), star=(214, 206, 255), barb=(255, 214, 110),
              p1=(255, 150, 120), p2=(255, 196, 150), p3=(214, 96, 128), storm=(255, 240, 210), moon=(214, 210, 226), gill=(120, 100, 190), lid=(70, 56, 146), mouth=(190, 50, 130))
P_TORPEDO = pal((176, 134, 90), (104, 74, 50), (250, 236, 206), (220, 184, 132), wing=torpedo_wing, mark=torpedo_mark, eyespot=(70, 170, 255), ink=(36, 26, 30), volt=(255, 236, 60), lid=(140, 104, 70))
P_PIXEL = pal((40, 200, 255), (24, 120, 230), (226, 250, 255), (160, 236, 255), wing=pixel_wing, mark=pixel_mark, volt=(255, 246, 40), g1=(255, 40, 200), lid=(24, 120, 230), mouth=(150, 10, 110), tooth=(255, 255, 255))
P_MANTA = pal((40, 48, 96), (22, 26, 60), (244, 246, 252), (88, 104, 168), gill=(96, 104, 140), spotgrey=(120, 128, 160), lid=(28, 34, 74), mouth=(150, 44, 74))
P_WHALE = pal((212, 218, 236), (176, 185, 210), (212, 218, 236), (232, 236, 249), void=(16, 16, 26), shade=(140, 149, 178), bone=(252, 246, 226), bone2=(214, 206, 184), bone3=(150, 144, 138), baleen=(232, 220, 186), baleen2=(104, 94, 92), lid=(188, 196, 218))

BEAD = dict(white=(255, 238, 176), pupil=(26, 12, 20), shine=(255, 255, 255))
MOBS = [
    Mob("Giant Lobster", "GiantLobster", lobster(), P_LOBSTER, paint_lobster, LOBSTER_CLIPS, 22, cube_eyes(**BEAD), KEY),
    Mob("Rock Lobster", "RockLobster", lobster(HAMMER_CLAW, HAMMER_THUMB, True), P_ROCK, paint_lobster, LOBSTER_CLIPS, 22, cube_eyes(white=(150, 255, 250), pupil=(20, 40, 60)), KEY),
    Mob("Giant Isopod", "GiantIsopod", isopod(), P_ISOPOD, paint_isopod, ISOPOD_CLIPS, 17,
        [Eye("Head", 0, 1, 4, 3, "front", white=(255, 236, 150), pupil=(40, 26, 40), pupil_at=(0, 1)), Eye("Head", 0, 1, 4, 3, "side", white=(255, 236, 150), pupil=(40, 26, 40), pupil_at=(0, 1))], KEY),
    Mob("Error Isopod", "ErrorIsopod", isopod(True), P_ERROR, paint_isopod, ISOPOD_CLIPS, 17,
        [Eye("Head", 0, 1, 4, 3, "front", white=(40, 255, 120), pupil=(10, 10, 14), pupil_at=(0, 1)), Eye("Head", 0, 1, 4, 3, "side", white=(40, 255, 120), pupil=(10, 10, 14), pupil_at=(0, 1))], KEY),
    Mob("Orbit Ray", "OrbitRay", stingray(True), P_ORBIT, paint_ray, STING_CLIPS, 17.5, cube_eyes(white=(255, 250, 220), pupil=(50, 16, 90)), KEY),
    Mob("Giant Stingray", "GiantStingray", stingray(), P_STING, paint_ray, STING_CLIPS, 17.5, cube_eyes(white=(255, 226, 110), pupil=(24, 18, 20)), KEY),
    Mob("Electric Ray", "ElectricRay", torpedo(), P_TORPEDO, paint_ray, TORPEDO_CLIPS, 12.5, cube_eyes(), KEY),
    Mob("Pixel Ray", "PixelRay", torpedo(True), P_PIXEL, paint_ray, TORPEDO_CLIPS, 12.5, cube_eyes(), KEY),
    Mob("Manta Ray", "MantaRay", manta(), P_MANTA, paint_manta, MANTA_CLIPS, 22.9, cube_eyes(3, 4), KEY),
    Mob("Hollow Whale", "HollowWhale", whale(), P_WHALE, paint_whale, WHALE_CLIPS, 32,
        [Eye("Head", 12, 4, 5, 5, "side", white=(10, 10, 16), pupil=(10, 10, 16), shine=(150, 214, 255), pupil_at=(1, 1), ring=(120, 130, 162))], KEY),
]
for m in MOBS:
    m.P["_b"] = {b.name: b for b in m.boxes}

if __name__ == "__main__":
    run("Shells", MOBS, "mobs_shells.py")
