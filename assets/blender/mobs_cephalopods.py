# The cephalopod guardians as box-mobs (see boxlib.py): five squid, an octopus, a cuttlefish and The Watcher.
# Every arm is a chain of tapering boxes with suckers on its inner side; the motion runs down each chain
# from root to tip, so the tips always trail. Clip sets: SquidClips (Giant, Humboldt, Colossal),
# VoidSquidClips (Singularity), GlitchSquidClips (404), OctopusClips, CuttlefishClips, WatcherClips.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxlib
from boxlib import *  # noqa: F401,F403

PI = math.pi

# A single central eye: Eye(face="front") always comes as a mirrored pair, so one that sits exactly in the
# middle gives the same eyelid twice. Keep one of them.
_eye_rects = boxlib.eye_rects


def eye_rects_once(mob):
    out = []
    for e in _eye_rects(mob):
        if not any(o["box"] == e["box"] and o["face"] == e["face"] and max(abs(o["at"][k] - e["at"][k]) for k in range(3)) < 0.01 for o in out):
            out.append(e)
    return out


boxlib.eye_rects = eye_rects_once

# ================================================================================= building
AXIS = {"f": (0, 0, -1), "b": (0, 0, 1), "r": (1, 0, 0), "l": (-1, 0, 0), "u": (0, 1, 0), "d": (0, -1, 0)}


def chain(name, start, axis, segs, parent, ov=0.45):
    """A limb: boxes name1, name2, ... along an axis. segs = [(width, height, length)]; ov = how far each
    box reaches into the one before (its joint sits in the middle of that overlap)."""
    out, pos, d = [], 0.0, AXIS[axis]
    for k, (w, h, l) in enumerate(segs):
        j, c = pos + (ov / 2 if k else 0), pos + l / 2
        size = (w, h, l) if axis in "fb" else (l, h, w) if axis in "lr" else (w, l, h)
        out.append(Box(f"{name}{k + 1}", tuple(start[q] + d[q] * j for q in range(3)), tuple(start[q] + d[q] * c for q in range(3)), size, parent))
        parent = f"{name}{k + 1}"
        pos += l - ov
    return out


def end_of(boxes, axis, back=0.3):
    """the tip of a chain, `back` studs in from its end"""
    b, d = boxes[-1], AXIS[axis]
    return tuple(b.at[q] + d[q] * (b.size[q] / 2 - back) for q in range(3))


# ================================================================================= painting helpers
EDGE = {}  # which edge of a face touches another face
for f in ("left", "right"):
    EDGE.update({(f, "top"): ("row", 0), (f, "bottom"): ("row", -1), (f, "front"): ("col", 0), (f, "back"): ("col", -1)})
for f in ("top", "bottom"):
    EDGE.update({(f, "left"): ("col", 0), (f, "right"): ("col", -1), (f, "front"): ("row", 0), (f, "back"): ("row", -1)})
for f in ("front", "back"):
    EDGE.update({(f, "left"): ("col", 0), (f, "right"): ("col", -1), (f, "top"): ("row", 0), (f, "bottom"): ("row", -1)})


def after_eyes(c, fn):
    """runs fn once the toolkit has painted this face's eyes (for pupils it can't draw itself)"""
    done = c.finish

    def finish():
        fn()
        done()
    c.finish = finish


def stamp(c, rows, i, j, colours, mirror=False):
    for b, r in enumerate(rows):
        for a, ch in enumerate(r[::-1] if mirror else r):
            if ch in colours:
                c.put(i + a, j + b, colours[ch], True)


def on_mask(mask, i, j):
    return 0 <= j < len(mask) and 0 <= i < len(mask[0]) and mask[j][i] != "."


def rim(c, mask, colour, width=1, skip=None, bright=False):
    """colours the outline of a cut-out; skip = the column that sits on the body"""
    for j in range(c.h):
        for i in range(c.w):
            if on_mask(mask, i, j) and any(not on_mask(mask, i + a * q, j + b * q) for q in range(1, width + 1) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)) if skip is None or i + a * q != skip):
                c.put(i, j, colour, bright)


def fin_skin(c, box, P):
    """a fin seen from above: dark at the body, pale edge, thin ribs"""
    m, right = P["masks"][box], box.endswith("R")
    c.fill(P["fin"] if c.face == "top" else mix(P["fin"], P["belly"], 0.45))
    for j in range(c.h):
        for i in range(c.w):
            out = i if right else c.w - 1 - i
            if out < 2:
                c.put(i, j, P["back"] if out == 0 else mix(P["back"], P["fin"], 0.5))
            elif (j + out // 3) % 4 == 0:
                c.put(i, j, mix(P["fin"], P["back"], 0.45))
    rim(c, m, P["finedge"], skip=-1 if right else c.w)


def arm_skin(c, box, P):
    """a tapering limb box: outer skin, pale inner side with suckers, a scalloped edge between them"""
    name, seg = box[:-1], int(box[-1])
    axis, inner, n = P["arms"][name]
    outer = mix(P["top"], P["tipcol"], (seg - 1) / max(1, n - 1)) if P.get("tipcol") else P["top"]
    along_cols = {"f": c.side, "b": c.side, "l": c.face in ("top", "bottom", "front", "back"), "r": c.face in ("top", "bottom", "front", "back"), "u": False, "d": False}[axis]
    end = {"f": "front", "b": "back", "l": "left", "r": "right", "u": "top", "d": "bottom"}[axis]
    c.fill(outer)
    if c.face == end:
        c.fill(mix(outer, P["inner"], 0.35))
        return
    n_along, n_across = (c.w, c.h) if along_cols else (c.h, c.w)

    def at(a, b, col, bright=False):
        c.put(a if along_cols else b, b if along_cols else a, col, bright)

    if c.face in inner:
        c.fill(P["inner"])
        for a in range(n_along):
            if n_across >= 4:  # two rows of suckers, staggered
                at(a, 1 if a % 2 else n_across - 2, P["sucker"], True)
                at(a, 0, mix(P["inner"], outer, 0.55))
                at(a, n_across - 1, mix(P["inner"], outer, 0.55))
            elif a % 2 == 0:
                at(a, n_across // 2, P["sucker"], True)
        return
    band = P.get("band")
    if band:
        for a in range(n_along):
            if (a + seg) % 4 < 2:
                for b in range(n_across):
                    at(a, b, band)
    else:
        for a in range(1, n_along, 3):  # a dark spot down the outside
            at(a, n_across // 2, mix(outer, P["back"], 0.6))
    for i in inner:
        e = EDGE.get((c.face, i))
        if e:
            for a in range(c.w if e[0] == "row" else c.h):
                if a % 2 == 0:
                    c.put(a, e[1], P["sucker"]) if e[0] == "row" else c.put(e[1], a, P["sucker"])


def dashes(c, col, every=(5, 3), size=(3, 1), start=(1, 1), j1=None):
    """staggered little bars: an ordered pattern, not noise"""
    j1 = c.h if j1 is None else j1
    for r, j in enumerate(range(start[1], j1, every[1])):
        for i in range(start[0] + (every[0] // 2 if r % 2 else 0), c.w, every[0]):
            c.rect(i, j, size[0], size[1], col)


def prepare(boxes, P, arms):
    """everything the painters look up"""
    P = dict(P)
    P["masks"] = {b.name: b.mask for b in boxes if b.mask}
    P["arms"] = arms
    P.setdefault("lid", P["back"])
    return P


# ================================================================================= motion helpers
def limb(name, vec, outs, tans=(0, 0, 0), swirl=False, last=None):
    """An arm that points forward (-Z) at rest. vec = which way is 'out' for the right-hand one (x, y).
    outs = turn away from the middle per box, tans = turn sideways. name ends in L or R."""
    sx = 1 if name.endswith("R") else -1
    pose = {}
    for k, o in enumerate(outs):
        g = tans[k]
        if swirl:
            bx, by = sx * vec[0] * o - vec[1] * g, vec[1] * o + sx * vec[0] * g
        else:
            bx, by = sx * (vec[0] * o - vec[1] * g), vec[1] * o + vec[0] * g
        box = last if last and k == len(outs) - 1 else f"{name}{k + 1}"
        pose[box] = (by, -bx, 0)
    return pose


def lead(fn, t, by=0.035):
    """follow-through for one-shots: the root boxes of every limb run ahead, the tips come last"""
    by *= min(1.0, t / 0.2)  # everything starts together, so nothing digs into the floor before the body lifts
    early, mid, late = fn(t + 2 * by), fn(t + by), fn(t)
    pose = dict(late[0])
    for src, end in ((early[0], "1"), (mid[0], "2")):
        for k, v in src.items():
            if k.endswith(end):
                pose[k] = v
    return pose, early[1]


def tremble(t, a, b, turns, power=1.0):
    """a shake that swells and fades between times a and b"""
    if not a < t < b:
        return 0.0
    return power * math.sin((t - a) / (b - a) * PI) * math.sin((t - a) * TAU * turns)


# ================================================================================= SQUID
FIN_ARROW = [  # giant squid: the tail is an arrow head
    "#...........",
    "###.........",
    "#####.......",
    "########....",
    "##########..",
    "############",
    "############",
    "###########.",
    "##########..",
    "#########...",
    "########....",
    "#######.....",
    "######......",
    "#####.......",
    "####........",
    "###.........",
    "##..........",
]
FIN_DIAMOND = [  # humboldt: wide and sharp
    "#............",
    "###..........",
    "#####........",
    "########.....",
    "##########...",
    "############.",
    "#############",
    "############.",
    "##########...",
    "########.....",
    "######.......",
    "#####........",
    "###..........",
    "##...........",
]
FIN_HEART = [  # colossal: huge round paddles
    ".####.......",
    "#######.....",
    "#########...",
    "##########..",
    "###########.",
    "###########.",
    "############",
    "############",
    "############",
    "############",
    "###########.",
    "###########.",
    "###########.",
    "##########..",
    "##########..",
    "#########...",
    "########....",
    "#######.....",
    "######......",
    "####........",
    "##..........",
]
FIN_TORN = [  # singularity: sickles bent back by its own pull
    "###..........",
    "######.......",
    "#########....",
    "###########..",
    "############.",
    "#############",
    ".....########",
    ".......######",
    "####....#####",
    "######...####",
    "#######...###",
    "########..##.",
    "...######.#..",
    ".....####....",
    "###....##....",
    "####....#....",
    "##...........",
]
FIN_STEPS = [  # 404: big square steps with a pixel missing here and there
    "###......",
    "###......",
    "######...",
    "######...",
    "###.#####",
    "#########",
    "######.##",
    "#########",
    "######...",
    "###.##...",
    "######...",
    "###......",
    "###......",
    "###......",
]
CLUB = [  # +X hand of a feeding tentacle, seen from above, row 0 = the tip
    "..#..",
    ".###.",
    "#####",
    "#####",
    "#####",
    "#####",
    ".###.",
    ".###.",
    "..#..",
    "..#..",
]
CLUB_HOOKS = [  # colossal: great swivelling hooks down both edges
    ".....#.....",
    "....###....",
    "h..#####..h",
    "hh.#####.hh",
    ".hh#####hh.",
    "..h#####h..",
    "h..#####..h",
    "hh.#####.hh",
    ".hh#####hh.",
    "..h#####h..",
    "h..#####..h",
    "hh.#####.hh",
    ".hh#####hh.",
    "..h#####h..",
    "....###....",
    "....###....",
]
CLUB_SLIM = [".#.", "###", "###", "###", "###", "###", ".#.", ".#."]
CLUB_POINTER = [  # 404: a mouse pointer
    "k........",
    "kk.......",
    "kwk......",
    "kwwk.....",
    "kwwwk....",
    "kwwwwk...",
    "kwwwwwk..",
    "kwwwwwwk.",
    "kwwwwkkkk",
    "kwkwwk...",
    "kk.kwwk..",
    "...kwwk..",
    "....kk...",
]
CLUB_SHARD = ["...#...", "..##...", "..###..", ".####..", ".#####.", "..####.", "..###..", ".####..", "..###..", "...##..", "...#..."]

OUT = {"Top": (0.55, 0.85), "Side": (1.0, 0.05), "Low": (0.6, -0.8), "Tent": (0.9, -0.35)}
SQUID_ARMS = {}
for _n, _in in (("Top", ("bottom",)), ("Low", ("top",))):
    for _s in "LR":
        SQUID_ARMS[_n + _s] = ("f", _in, 3)
SQUID_ARMS["SideL"] = ("f", ("right",), 3)
SQUID_ARMS["SideR"] = ("f", ("left",), 3)
SQUID_ARMS["TentL"] = ("f", (), 3)
SQUID_ARMS["TentR"] = ("f", (), 3)


def squid(mantle=(4.0, 4.0, 6.0), rear=(3.0, 3.0, 4.0), tip=(1.67, 1.67, 2.67), head=(3.67, 3.33, 3.0), eyebar=(6.0, 2.67, 2.67),
          arm=((1.33, 1.33, 2.33), (1.0, 1.0, 2.67), (0.67, 0.67, 2.67)), crown=1.0, tent=((0.67, 0.67, 4.33), (0.6, 0.6, 4.0)),
          club=CLUB, clubplane="top", fin=FIN_ARROW, fin_y=0.5, fin_z=0.2, siphon=True, beak=True, glass=None, eye_y=0.6, arms_y=0.0, head_y=0.0, extra=()):
    """Arms lead, mantle behind. The belly is 2.5 studs up in every squid, so they share the lying-down pose."""
    cy = 2.5 + mantle[1] / 2
    z0 = -0.7
    zb = z0 + mantle[2]  # where the mantle ends
    hz = z0 + 0.2 - head[2]  # the head's front face
    b = [
        Box("Mantle", (0, cy, 0), (0, cy, z0 + mantle[2] / 2), mantle, glass=glass),
        Box("Rear", (0, cy, zb - 0.4), (0, cy + 0.1, zb - 0.4 + rear[2] / 2), rear, "Mantle"),
        Box("Head", (0, cy, z0), (0, cy + head_y, hz + head[2] / 2), head, "Mantle"),
    ]
    ze = zb - 0.4 + rear[2]
    if tip:
        b.append(Box("Tip", (0, cy + 0.1, ze - 0.3), (0, cy + 0.17, ze - 0.4 + tip[2] / 2), tip, "Rear"))
    if eyebar:
        b.append(Box("Eyes", (0, cy + eye_y, hz + head[2] / 2), (0, cy + eye_y, hz + 0.07 + eyebar[2] / 2), eyebar, "Head"))
    fx = rear[0] / 2 - 0.25
    b += pair("Fin", (fx, cy + fin_y, zb + fin_z + 1.0), (fx + len(fin[0]) / 6, cy + fin_y, zb + fin_z + len(fin) / 6), mask=fin, plane="top", thick=0.45, parent="Rear")
    if siphon:
        b.append(Box("Siphon", (0, cy - mantle[1] / 2 + 0.3, z0 + 0.4), (0, cy - mantle[1] / 2 + 0.17, z0 - 0.4), (1.67, 1.0, 2.0), "Mantle"))
    ay = cy + arms_y
    if beak:
        b += [Box("BeakTop", (0, ay + 0.1, hz + 0.3), (0, ay + 0.33, hz - 0.5), (1.33 * crown, 0.8 * crown, 1.67), "Head"),
              Box("BeakLow", (0, ay - 0.1, hz + 0.3), (0, ay - 0.37, hz - 0.35), (1.1 * crown, 0.67 * crown, 1.33), "Head")]
    zs = hz + 0.4
    for name, x, y in (("Top", 0.82, 0.93), ("Side", 1.22, -0.12), ("Low", 0.72, -0.97)):
        for sx, side in ((-1, "L"), (1, "R")):
            b += chain(name + side, (sx * x * crown, ay + y * crown, zs), "f", arm, "Head")
    cw, ch = len(club[0]) / PX, len(club) / PX
    for sx, side in ((-1, "L"), (1, "R")):
        t = chain("Tent" + side, (sx * 1.35 * crown, ay - 0.75 * crown, zs), "f", tent, "Head", ov=0.35)
        e = end_of(t, "f", 0.2)
        m = club if side == "R" else flip(club)
        t.append(Box("Club" + side, e, (e[0], e[1], e[2] - ch / 2 + 0.25), parent=t[-1].name, mask=m, plane=clubplane, thick=0.5))
        b += t
    b += list(extra)
    return b


def squid_skin(c, box, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if box[:-1] in P["arms"]:
        return arm_skin(c, box, P)
    if box in ("Mantle", "Rear", "Tip"):
        c.countershade(top, belly, 0.72)
        if c.face == "top":
            w = 4 if box == "Mantle" else 2
            c.rect(c.w // 2 - w // 2, 0, w, c.h, back)
        if box == "Mantle":  # the open rim of the mantle
            if c.side:
                c.col(0, back)
                c.col(1, mix(top, belly, 0.55))
            elif c.face in ("top", "bottom"):
                c.row(0, back)
                c.row(1, mix(top, belly, 0.55))
            elif c.face == "front":
                c.fill(back)
    elif box == "Head":
        c.countershade(top, belly, 0.8)
        if c.face == "front":
            c.fill(P["mouth"])
        elif c.face == "top":
            c.rect(c.w // 2 - 1, 0, 2, c.h, back)
    elif box == "Eyes":
        c.fill(top)
        if c.face == "bottom":
            c.fill(mix(top, belly, 0.5))
        elif c.face == "top":
            c.border(back)
        eye_art(c, P)
    elif box.startswith("Fin"):
        fin_skin(c, box, P)
    elif box == "Siphon":
        c.fill(belly)
        if c.face == "front":
            c.fill(back)
            c.border(mix(belly, top, 0.4))
    elif box.startswith("Beak"):
        c.fill(P["beak"])
        tip = (206, 150, 96)  # a horn-coloured cutting edge
        if c.side:
            c.col(0, mix(P["beak"], tip, 0.5))
            c.row(-1 if box == "BeakTop" else 0, tip)
        elif c.face == "top":
            c.row(0, mix(P["beak"], tip, 0.5))
        elif c.face == "front":
            c.row(-1 if box == "BeakTop" else 0, tip)
    elif box.startswith("Club"):
        m = P["masks"][box]
        c.fill(P["inner"])
        for j in range(c.h):
            for i in range(c.w):
                if (i + j) % 2 == 0 and 0 < i < c.w - 1:
                    c.put(i, j, P["sucker"], True)
        rim(c, m, P["top"])
    else:
        c.fill(top)
    if P.get("mark"):
        P["mark"](c, box, P)


BODY = ("Mantle", "Rear", "Tip")


def giant_mark(c, box, P):
    """long dark dashes that follow the body, thinning out towards the belly"""
    if box in BODY and c.side:
        dashes(c, P["back"], every=(6, 3), size=(3, 1), start=(3, 1), j1=round(c.h * 0.62))
        dashes(c, P["light"], every=(6, 3), size=(1, 1), start=(5, 2), j1=round(c.h * 0.6))
    if box in BODY and c.face == "top":
        for j in range(2, c.h, 4):
            c.put(1, j, P["light"])
            c.put(-2, j, P["light"])
    if box == "Eyes" and c.side:
        c.row(0, P["back"])


def humboldt_mark(c, box, P):
    """rings of hot red that flash round a dark body"""
    if box in BODY and c.face not in ("front", "back"):
        n = c.w if c.side else c.h
        for a in range(2, n):
            if a % 5 in (2, 3):
                for b in range(c.h if c.side else c.w):
                    i, j = (a, b) if c.side else (b, a)
                    c.put(i, j, P["flash"] if a % 5 == 2 else mix(P["flash"], P["back"], 0.45), a % 5 == 2)
    if box == "Head" and c.face in ("left", "right", "top"):
        (c.col if c.side else c.row)(-2, P["flash"])
    if box.startswith("Fin") and c.face == "top":
        right = box.endswith("R")
        for j in range(2, c.h, 4):
            for i in range(c.w):
                if (i if right else c.w - 1 - i) > 1:
                    c.put(i, j, P["flash"], True)
        rim(c, P["masks"][box], P["finedge"], skip=-1 if right else c.w)


def colossal_mark(c, box, P):
    """a heavy dark saddle with ragged edges and old sucker scars"""
    if box in BODY and c.side:
        for i in range(2 if box == "Mantle" else 0, c.w):
            d = 3 + (i // 2) % 3 + (2 if (i // 5) % 2 else 0)
            for j in range(min(c.h - 3, d)):
                c.put(i, j, P["back"])
    if box in ("Mantle", "Rear") and c.face == "top":
        c.fill(P["back"])
        dashes(c, P["top"], every=(5, 5), size=(2, 2), start=(1, 3))
    if box == "Mantle" and c.side:  # ring scars from an old fight
        ring = [".ss.", "s..s", "s..s", ".ss."]
        for i, j in ((6, 7), (11, 9), (13, 5)):
            for b, r in enumerate(ring):
                for a, ch in enumerate(r):
                    if ch == "s":
                        c.put(i + a, j + b, P["scar"])
    if box == "Brow":
        c.fill(P["back"])
        if c.face in ("front", "left", "right"):
            c.row(-1, mul(P["back"], 0.6))
    if box.startswith("Club"):
        for j, r in enumerate(P["masks"][box]):
            for i, ch in enumerate(r):
                if ch == "h":
                    c.put(i, j, P["hook"], True)


def star_mark(c, box, P):
    """a night sky: a few bright stars, faint violet swirls"""
    if box in ("Rear", "Tip", "Head", "Collar", "FinL", "FinR") and c.face not in ("front",):
        for _ in range(max(1, c.w * c.h // 22)):
            c.put(c.rnd.randrange(c.w), c.rnd.randrange(c.h), c.rnd.choice((P["star"], P["nebula"], P["nebula"])), True)
    if box == "Collar":
        c.border(P["nebula"])
    if box == "Rear" and c.face == "front":
        c.fill(P["nebula"])


def squid_eye(w=6, h=6, j=1, front=3, white=(255, 240, 196), ring=None):
    """An eyeball that wraps round the front corner of the Eyes box: the toolkit lays the white (and the
    eyelids), eye_art() draws the pupil over the corner."""
    return [Eye("Eyes", 0, j, w, h, white=white, pupil=white, shine=None, ring=ring),
            Eye("Eyes", 0, j, front, h, face="front", white=white, pupil=white, shine=None, ring=ring)]


def eye_art(c, P):
    """stamps P["eye"] = (first row, side art, front art, colours) once the whites are down; front art column 0 = the outer corner"""
    if not (c.side or c.face == "front"):
        return
    j, side, front, colours = P["eye"]

    def draw():
        if c.side:
            stamp(c, side, 0, j, colours)
        else:
            stamp(c, front, 0, j, colours)
            stamp(c, front, c.w - len(front[0]), j, colours, mirror=True)
    after_eyes(c, draw)


ROUND = (["bbbb..", "kkkbb.", "kskk..", "kkkk..", "kkk...", "......"], ["bbb", "kbb", "kk.", "kk.", "k..", "..."])
SLY = (["bbb..", "kk.bb", "ks...", "kk..."], ["bb", "kb", "k.", "k."])


# ---------------------------------------------------------------- squid clips
PAIRS = ("Top", "Side", "Low")


def crown(outs, tans=(0, 0, 0), t=0.0, amp=(0, 0, 0), lag=0.9, step=0.8, alt=0.5, cyc=1, side=0.6, swirl=False, scale_by=None):
    """All six arms: a held shape (outs, tans per box) plus a wave that runs from root to tip.
    step = delay from one pair to the next, alt = delay between left and right."""
    pose = {}
    for i, name in enumerate(PAIRS):
        for sx, lr in ((-1, "L"), (1, "R")):
            ph = -step * i + (alt if sx > 0 else 0)
            k_ = (scale_by or {}).get(name, 1.0)
            o = [outs[k] * k_ + amp[k] * s(cyc * t, ph - lag * k) for k in range(3)]
            g = [tans[k] + side * amp[k] * s(cyc * t, ph + 1.4 - lag * k) for k in range(3)]
            pose.update(limb(name + lr, OUT[name], o, g, swirl))
    return pose


def feelers(outs, tans=(0, 0, 0), t=0.0, amp=(0, 0, 0), lag=0.8, alt=1.2, cyc=1):
    """the two long feeding tentacles"""
    pose = {}
    for sx, lr in ((-1, "L"), (1, "R")):
        ph = alt if sx > 0 else 0
        o = [outs[k] + amp[k] * s(cyc * t, ph - lag * k) for k in range(3)]
        g = [tans[k] + 0.8 * amp[k] * s(cyc * t, ph + 1.5 - lag * k) for k in range(3)]
        pose.update(limb("Tent" + lr, OUT["Tent"], o, g, last="Club" + lr))
    return pose


def fins(up, sweep=0.0, flick=0.0):
    return {"FinR": (flick, -sweep, up), "FinL": (flick, sweep, -up)}


def pulse(t, ph=0.0):
    """0..1: squeezes fast, fills slowly"""
    return 0.5 + 0.5 * math.sin(TAU * t + ph + 0.55 * math.sin(TAU * t + ph))


def squid_swim(t):
    p, late = pulse(t), pulse(t, -1.0)
    pose = add(
        crown((0.20 + 0.34 * p, -0.10 - 0.10 * late, 0.34), t=t, amp=(0.05, 0.15, 0.26), lag=1.0, step=0.7),
        feelers((0.22 + 0.10 * p, -0.16, -0.14), t=t, amp=(0.07, 0.12, 0.22), lag=0.9),
        fins(0.10 + 0.42 * s(t, -0.4), 0.08 * s(t, 0.8), 0.10 * s(t, -1.4)),
        {"Rear": (0.07 * s(t, -0.9), 0.03 * s(t), 0), "Tip": (0.13 * s(t, -1.7), 0, 0), "Head": (0.05 * s(t, 0.6), 0, 0),
         "BeakTop": (0.08 * p, 0, 0), "BeakLow": (-0.10 * p, 0, 0), "Siphon": (0.10 - 0.2 * p, 0, 0)})
    return pose, (0, 0.25 * s(t, 0.6), 0.55 * s(t, 0.9), 0.05 * s(t, 1.6), 0.02 * s(t), 0.04 * s(t, 0.7))


def squid_chase(t):
    """arms claw at the thief left, right, left; the tentacles lash; the fins row flat out"""
    pose = add(
        crown((0.50, -0.28, -0.16), t=t, amp=(0.40, 0.44, 0.60), lag=1.05, step=0.9, alt=PI, side=0.7, scale_by={"Low": 0.40}),
        feelers((0.34, -0.26, -0.10), t=t, amp=(0.26, 0.34, 0.5), lag=1.0, alt=PI),
        fins(0.05 + 0.62 * s(t, -0.3), 0.25 + 0.12 * s(t, 0.9), 0.16 * s(t, -1.3)),
        {"Rear": (0.12 * s(t, -0.8), 0.22 * s(t, -0.6), 0), "Tip": (0.18 * s(t, -1.6), 0.34 * s(t, -1.4), 0),
         "Head": (0.08 * s(t, 0.5), 0.16 * s(t, 0.5), 0), "Siphon": (-0.25 + 0.2 * s(t), 0, 0),
         "BeakTop": (0.26 + 0.24 * s(2 * t), 0, 0), "BeakLow": (-0.32 - 0.28 * s(2 * t), 0, 0)})
    return pose, (0.16 * s(t, 2.0), 0.75 + 0.18 * s(2 * t, 0.4), 0.45 * s(2 * t, 1.2), -0.02 + 0.05 * s(2 * t), 0.11 * s(t, 3.4), 0.20 * s(t, 0.6))


def squid_idle(t):
    pose = add(
        crown((0.30, -0.02, 0.44), t=t, amp=(0.05, 0.10, 0.20), lag=1.1, step=1.0, scale_by={"Low": 0.9}),
        feelers((0.36, -0.42, 0.12), (-0.10, 0.1, 0), t=t, amp=(0.05, 0.10, 0.20)),
        fins(0.02 + 0.24 * s(2 * t, -0.4), 0, 0.12 * s(2 * t, -1.6)),
        {"Rear": (0.04 * s(t, -0.9), 0.05 * s(t, -0.5), 0), "Tip": (0.07 * s(t, -1.6), 0.08 * s(t, -1.2), 0),
         "Head": (0.04 * s(t, 1.0), 0.13 * s(t), 0), "BeakTop": (0.05, 0, 0), "BeakLow": (-0.10 - 0.07 * s(t), 0, 0), "Siphon": (0.08 * s(t), 0, 0)})
    return pose, (0, 0.22 * s(t), 0, 0.03 * s(t, 1.0), 0.03 * s(t, 0.4), 0.03 * s(t, 2.0))


def squid_sleep(t):
    """flat on the sand, arms poured out in front, tips curled in, fins resting on the floor"""
    b = s(t)
    pose = {}
    for name, down, out, tip in (("Top", (-0.34, 0.10, 0.06), (0.16, 0.10, 0.45), 0.0), ("Side", (-0.26, 0.10, 0.15), (0.48, 0.16, -0.5), 0.0), ("Low", (-0.02, 0.04, 0.02), (0.30, -0.18, -0.55), 0.0)):
        for sx, lr in ((-1, "L"), (1, "R")):
            for k in range(3):
                wob = 0.02 * s(t, -0.8 * k - (0.7 if sx > 0 else 0)) * (k + 1)
                pose[f"{name}{lr}{k + 1}"] = (down[k] + (0.012 * b if k == 0 else 0), -sx * (out[k] + wob), 0)
    for sx, lr in ((-1, "L"), (1, "R")):
        pose["Tent" + lr + "1"] = (-0.05, -sx * 0.62, 0)
        pose["Tent" + lr + "2"] = (0.04, sx * (0.75 + 0.02 * b), 0)
        pose["Club" + lr] = (0.02, sx * 0.6, 0)
    pose.update(fins(-0.42 + 0.03 * b))
    pose.update({"Rear": (0.05 + 0.02 * b, 0.05, 0), "Tip": (0.06 + 0.03 * s(t, -0.8), 0.08, 0), "Head": (-0.05 + 0.02 * b, 0, 0),
                 "Siphon": (0.12, 0, 0)})
    return pose, (0, -2.45 + 0.07 * b, 0, 0.0 + 0.008 * b, 0, 0.03)


CLEAR = {"SideL1": (-0.42, 0, 0), "SideR1": (-0.42, 0, 0)}  # keeps the side arms below the eyes when the crown opens


def squid_threat():
    pose = add(crown((1.02, 0.22, 0.34)), CLEAR, feelers((0.95, 0.35, -0.5), (0.35, 0.3, 0.2)), fins(0.75, -0.1),
               {"Rear": (-0.12, 0, 0), "Tip": (-0.2, 0, 0), "Head": (0.10, 0, 0), "BeakTop": (0.62, 0, 0), "BeakLow": (-0.75, 0, 0)})
    return pose, (0, 1.9, 0.6, 0.30, 0, 0)


def squid_wake(t):
    a, z = squid_sleep(0), squid_idle(0)
    jolt = (add(crown((0.62, 0.5, -0.5), scale_by={"Low": 0.3}), feelers((0.7, -0.6, 0.6)), fins(0.6), {"Rear": (-0.25, 0, 0), "Tip": (-0.4, 0, 0), "Head": (0.25, 0, 0)}), (0, 0.9, 0.9, 0.12, 0, 0))
    gather = (add(crown((0.12, -0.25, -0.3)), feelers((0.3, -0.9, 0.5)), fins(-0.4), {"Rear": (0.12, 0, 0), "Tip": (0.2, 0, 0), "Head": (-0.1, 0, 0)}), (0, 0.4, 1.0, -0.06, 0, 0))
    roar = squid_threat()
    pose, root = lead(lambda q: keys(q, (0, a), (0.15, jolt, ease_out), (0.34, gather), (0.5, roar, back_out), (0.78, roar), (1, z)), t, 0.025)
    w, v = tremble(t, 0.46, 0.92, 7.5), tremble(t, 0.46, 0.92, 7.5, 1.0)
    if w:
        shake = {}
        for name in PAIRS:
            for sx, lr in ((-1, "L"), (1, "R")):
                shake.update({f"{name}{lr}1": (0, 0.07 * w * sx, 0), f"{name}{lr}2": (0.10 * w, 0.10 * w, 0), f"{name}{lr}3": (0.22 * v, -0.2 * v * sx, 0)})
        shake.update({"FinL": (0, 0, 0.16 * w), "FinR": (0, 0, -0.16 * w), "Head": (0, 0.07 * w, 0), "Tip": (0, 0.2 * w, 0)})
        pose = add(pose, shake)
    return pose, root


def squid_attack(t):
    """arms thrown open like an umbrella, the folded tentacles shoot out, then everything whips shut"""
    rest = squid_swim(0)
    flare = (add(crown((1.12, 0.30, 0.42)), CLEAR, feelers((0.80, -1.42, 1.0)), fins(0.7, -0.15),
                 {"Rear": (0.12, 0, 0), "Tip": (0.22, 0, 0), "Head": (0.12, 0, 0), "BeakTop": (0.6, 0, 0), "BeakLow": (-0.75, 0, 0)}), (0, 0.5, 2.0, 0.16, 0, 0))
    shoot = (add(crown((0.70, 0.20, 0.45)), CLEAR, feelers((0.04, 0.0, 0.0)), fins(-0.35, 0.4),
                 {"Rear": (-0.05, 0, 0), "Tip": (-0.1, 0, 0), "Head": (0.04, 0, 0), "BeakTop": (0.6, 0, 0), "BeakLow": (-0.75, 0, 0)}), (0, 0.1, -2.0, -0.02, 0, 0))
    shut = (add(crown((0.16, -0.34, -0.62)), feelers((0.16, -0.30, -0.55)), fins(-0.55, 0.5),
                {"Rear": (0.04, 0, 0), "Tip": (0.08, 0, 0), "Head": (-0.10, 0, 0), "BeakTop": (0.02, 0, 0), "BeakLow": (-0.02, 0, 0)}), (0, 0, -3.2, -0.08, 0, 0))
    pose, root = lead(lambda q: keys(q, (0, rest), (0.30, flare, ease_out), (0.36, flare), (0.44, shoot, ease_in), (0.52, shut, ease_out), (0.80, shut), (1, rest)), t, 0.02)
    if 0.5 < t < 0.85:  # squeezes and shakes what it caught
        k = 1 - (t - 0.5) / 0.35
        w = math.sin((t - 0.5) * TAU * 6)
        pose = add(pose, crown((0.05 * k * w, 0.08 * k * w, 0.12 * k * w)), {"Head": (0.05 * k * w, 0.28 * k * w, 0), "Rear": (0, -0.2 * k * w, 0), "Tip": (0, -0.35 * k * w, 0)})
        root = root[:5] + (root[5] + 0.12 * k * w,)
    return pose, root


SQUID_CLIPS = ClipSet("SquidClips", [
    ("Swim", "cycle", 1.8, squid_swim), ("Chase", "cycle", 0.7, squid_chase), ("Idle", "cycle", 3.2, squid_idle),
    ("Sleep", "cycle", 4.0, squid_sleep), ("Attack", "once", 1.0, squid_attack), ("Wake", "once", 1.4, squid_wake),
], {"Attack": 0.5}, optional=("Siphon", "Tip", "BeakTop", "BeakLow"))


# ---------------------------------------------------------------- singularity: arms turn like a galaxy
def without(pose, *names):
    return {k: v for k, v in pose.items() if k not in names}


def swirled(fn, turn, ring=(0.30, 1), keep=1.0, lift=0.8):
    """the same clip with every arm bent the same way round (a vortex), plus the tilting disc and the core"""
    def out(t):
        pose, root = fn(t)
        pose = without(pose, "BeakTop", "BeakLow", "Siphon")
        k = turn(t) if callable(turn) else turn
        for name in PAIRS:
            for lr in "LR":
                sx = 1 if lr == "R" else -1
                vx, vy = OUT[name]
                for q in range(3):
                    box = f"{name}{lr}{q + 1}"
                    g = k * (0.55, 0.9, 1.15)[q]
                    x, y, z = pose[box]
                    pose[box] = (x * keep + sx * vx * g, y * keep + vy * g, z)
        a, cyc = ring
        w = math.sin(PI * min(1, max(0, t))) if cyc == 0 else 1.0
        c_ = max(1, cyc)
        pose["Disc"] = (0.10 + a * w * math.cos(TAU * c_ * t), 0, 0.22 + a * w * math.sin(TAU * c_ * t))
        pose["Core"] = (0.5 * s(c_ * t), 0.5 * s(c_ * t, 1.6), 0.4 * s(c_ * t, 3.0))
        up = lift(t) if callable(lift) else lift
        return pose, (root[0], root[1] + up) + tuple(root[2:])
    return out


VOID_CLIPS = ClipSet("VoidSquidClips", [
    ("Swim", "cycle", 2.2, swirled(squid_swim, lambda t: 0.30 + 0.08 * s(t), (0.16, 1))),
    ("Chase", "cycle", 0.8, swirled(squid_chase, 0.22, (0.24, 1))),
    ("Idle", "cycle", 3.6, swirled(squid_idle, lambda t: 0.34 + 0.05 * s(t), (0.12, 1))),
    ("Sleep", "cycle", 4.4, swirled(squid_sleep, 0.0, (0.03, 1), lift=0.12)),
    ("Attack", "once", 1.0, swirled(squid_attack, lambda t: 0.45 * math.sin(PI * min(1, t / 0.5)) if t < 0.5 else 0.0, (0.35, 0))),
    ("Wake", "once", 1.4, swirled(squid_wake, lambda t: 0.40 * smooth((t - 0.35) / 0.2), (0.30, 0), lift=lambda t: 0.12 + 0.68 * smooth(t / 0.15))),
], {"Attack": 0.5})


# ---------------------------------------------------------------- 404: frames drop, slices of it slip out of place
def dropped(fn, steps, jerk=1.0, loop=True, lift=0.9):
    """holds each pose for a moment, then skips to the next one, with a few boxes thrown out of line"""
    def out(t):
        k = math.floor(t * steps + 1e-6)
        inside = t * steps - k
        q = (k + min(1.0, inside * 2.6)) / steps  # most of the step in the first third, then it hangs
        pose, root = fn(min(1.0, q) if not loop else q)
        r = random.Random(404 + (k % steps))
        r2 = random.Random(404 + ((k + 1) % steps))
        m = min(1.0, inside * 3.0)

        def g(a):
            return (r.uniform(-a, a) * (1 - m) + r2.uniform(-a, a) * m) * jerk
        for q in ("TopL", "TopR"):  # keep the top arms out of its face
            for n in "123":
                x, y, z = pose[q + n]
                pose[q + n] = (x * 0.4 if x > 0 else x, y * 1.2, z)
        pose = add(without(pose, "BeakTop", "BeakLow", "Siphon", "Tip"), {"SliceA": (0, 0, g(0.32)), "SliceB": (0, 0, g(0.45)), "Head": (0, 0, g(0.10)), "Sign": (g(0.06), 0, g(0.16)), "Rear": (0, g(0.10), 0)})
        up = lift(t) if callable(lift) else lift
        return pose, (root[0], root[1] + up) + tuple(root[2:])
    return out


GLITCH_CLIPS = ClipSet("GlitchSquidClips", [
    ("Swim", "cycle", 2.0, dropped(squid_swim, 10)), ("Chase", "cycle", 0.8, dropped(squid_chase, 8, 1.5)), ("Idle", "cycle", 3.2, dropped(squid_idle, 8, 0.8)),
    ("Sleep", "cycle", 4.0, dropped(squid_sleep, 8, 0.25, lift=0.4)), ("Attack", "once", 1.0, dropped(squid_attack, 20, 1.3, False)), ("Wake", "once", 1.4, dropped(squid_wake, 14, 1.6, False, lift=lambda t: 0.4 + 0.5 * smooth(t / 0.15))),
], {"Attack": 0.5})


# ---------------------------------------------------------------- the five squid
def singularity_boxes():
    disc, n = [], 35
    for j in range(n):
        row = ""
        for i in range(n):
            x, y = i - n // 2, j - n // 2
            r = math.hypot(x, y)
            row += "#" if 11.6 <= r <= 17.4 and not (14.0 < r < 15.0 and abs(abs(x) - abs(y)) > 2) else "."
        disc.append(row)
    for j in range(n):  # four spokes hold it on
        for i in range(n):
            if min(abs(i - n // 2), abs(j - n // 2)) <= 1 and 5.5 < math.hypot(i - n // 2, j - n // 2) < 13:
                disc[j] = disc[j][:i] + "#" + disc[j][i + 1:]
    b = squid(mantle=(4.33, 4.33, 6.33), rear=(3.33, 3.33, 3.67), tip=(1.67, 1.67, 2.67), fin=FIN_TORN, fin_z=-0.2, club=CLUB_SHARD, siphon=False, beak=False,
              glass=(26, 8, 52, 0.5))
    cy = 2.5 + 4.33 / 2
    zc = -0.7 + 6.33 / 2 + 0.2
    b += [Box("Core", (0, cy, zc), (0, cy, zc), (2.67, 2.67, 2.67), "Mantle", glow=(214, 110, 255), light=20),
          Box("Disc", (0, cy, zc), (0, cy, zc), parent="Mantle", mask=disc, plane="top", thick=0.3, glow=(255, 168, 92)),
          Box("Collar", (0, cy, -0.7), (0, cy, -0.55), (4.67, 4.67, 0.8), "Mantle")]
    return b


SAD = {"k": (16, 18, 22), "w": (255, 255, 255), "g": (40, 235, 120), "m": (255, 40, 200), "b": (110, 200, 255), "y": (255, 232, 90), "s": (214, 220, 228), "c": (70, 240, 255)}
PICTURE = [  # the 'picture not found' picture, torn down the middle ('.' = the gap)
    "kkkkkkkkk..kkkkk",
    "kbbbbbbk..kbbbbk",
    "kbyybbbk.kbbbbbk",
    "kbyybbk..kbbbbbk",
    "kbbbbk..kbbbgbbk",
    "kbbbbbk.kbbgggbk",
    "kbbgbbbk.kgggggk",
    "kbgggbbk..kggggk",
    "kgggggk..kgggggk",
    "kgggggk.kggggggk",
    "kkkkkkkk.kkkkkkk",
]
DIGITS = {"4": ["#.#", "#.#", "###", "..#", "..#"], "0": ["###", "#.#", "#.#", "#.#", "###"]}


def checker(c, a, b, n=2):
    for j in range(c.h):
        for i in range(c.w):
            c.put(i, j, a if (i // n + j // n) % 2 == 0 else b, True)


def error_boxes():
    b = squid(mantle=(4.33, 4.33, 5.33), rear=(3.33, 3.33, 3.0), tip=None, head=(5.0, 6.33, 3.33), head_y=1.03, eyebar=None, arms_y=-0.85, crown=0.92, fin=FIN_STEPS, fin_z=-0.25,
              club=CLUB_POINTER, siphon=False, beak=False)
    cy = 2.5 + 4.33 / 2
    b += [Box("SliceA", (0, cy, 4.6), (0.55, cy + 0.2, 5.0), (4.0, 4.0, 1.0), "Mantle"),
          Box("SliceB", (0, cy, 6.6), (-0.5, cy - 0.1, 6.5), (3.6, 3.0, 0.67), "Rear"),
          Box("Sign", (0, cy + 2.13, 2.6), (0, cy + 3.6, 2.7), (0.67, 3.0, 5.0), "Mantle")]
    return b


def error_skin(c, box, P):
    K = SAD
    white, green, pink, black = K["w"], K["g"], K["m"], K["k"]
    if box.startswith("Club"):
        c.fill(white)
        return
    if box[:-1] in P["arms"]:
        name, seg = box[:-1], int(box[-1])
        kind = ("TopL", "SideR", "LowL", "TopR", "SideL", "LowR", "TentL", "TentR").index(name)
        if name.startswith("Tent"):
            c.fill(black)
            c.stripes(green, 3, 1, vertical=c.side)
            return
        if (kind + seg) % 4 == 0:  # texture not found
            return checker(c, pink, black)
        arm_skin(c, box, {**P, "top": (green, white, pink, K["c"])[(kind + seg) % 4], "tipcol": None})
        return
    if box == "Head":
        c.fill(green)
        c.border(black)
        if c.face == "front":
            c.fill(white)
            c.border(black)
            c.rect(1, 1, c.w - 2, 1, green, True)
        elif c.face == "bottom":
            c.fill(black)
        elif c.side:
            c.rect(1, 1, c.w - 2, 2, black)
            for i, col in ((2, pink), (4, K["y"]), (6, K["c"])):  # window buttons
                c.put(i, 1, col, True)
            for j in range(5, c.h - 2, 3):  # lines of code that lead nowhere
                c.rect(2, j, 3 + (j * 7) % 5, 1, mul(green, 0.55))
    elif box in ("Mantle", "Rear"):
        c.fill(white)
        c.border(K["s"])
        if box == "Mantle" and c.side:
            for j, r in enumerate(PICTURE):
                for i, ch in enumerate(r):
                    if ch != ".":
                        c.put(i, j + 1, K[ch], True)
        elif box == "Mantle" and c.face == "top":
            c.fill(green)
            c.border(black)
        elif c.face == "top":
            c.fill(green)
        elif c.face == "back":
            checker(c, pink, black)
        elif c.side:
            c.stripes(K["s"], 3, 1, start=1, vertical=False)
    elif box == "SliceA":
        checker(c, pink, black)
    elif box == "SliceB":
        c.fill(K["c"])
        c.stripes(black, 3, 1, vertical=c.side)
    elif box == "Sign":
        c.fill(black)
        if c.side:
            c.rect(0, 0, c.w, 2, pink, True)
            c.put(1 if c.face == "right" else -2, 0, white, True)
            text, x = "404", 2
            for d in text if c.face == "left" else text[::-1]:
                stamp(c, DIGITS[d], x, 3, {"#": green}, mirror=c.face == "right")
                x += 4
            c.row(-1, green)
    elif box.startswith("Fin"):
        right = box.endswith("R")
        for j in range(c.h):
            for i in range(c.w):
                o = i if right else c.w - 1 - i
                c.put(i, j, pink if o < 3 else K["y"] if o < 6 else K["c"], True)
        if c.face == "bottom":
            c.fill(black)


def sad_eyes(c, box, P):
    """worried brows, two tall eyes, a tear and a turned-down mouth, on the window above the arms"""
    if box == "Head" and c.face == "front":
        def draw():
            k = {"k": SAD["k"], "c": SAD["c"], "b": (60, 130, 255)}
            stamp(c, ["..kk", "kk.."], 2, 3, k)
            stamp(c, ["kk..", "..kk"], 9, 3, k)
            stamp(c, ["..kkkkk..", ".k.....k.", "k.......k"], 3, 9, k)
            stamp(c, ["c", "c", "b"], 2, 8, k)
        after_eyes(c, draw)


def error_paint(c, box, P):
    error_skin(c, box, P)
    sad_eyes(c, box, P)


# ================================================================================= OCTOPUS
WEB = [  # one of four skirts of skin between the arms, hinge at row 0 (drawn for the front, tip away)
    "...##.............##...",
    "..####...........####..",
    ".#######.......#######.",
    "#########.....#########",
    "###########.###########",
    ".#####################.",
    "..###################..",
    "...#################...",
    "....###############....",
]
OCTO = {"A": ("f", 0.40), "B": ("s", 1.16), "C": ("s", 1.98), "D": ("b", 2.74)}  # rest axis, usual heading (0 = front, pi = back)
OCTO_REST = {"A": 0.0, "B": PI / 2, "C": PI / 2, "D": PI}
OCTO_ARMS = {f"Arm{a}{lr}": (ax if ax != "s" else ("r" if lr == "R" else "l"), ("bottom",), 3) for a, (ax, _) in OCTO.items() for lr in "LR"}


def octopus():
    y = 3.0  # belly height
    seg = ((1.67, 1.5, 2.67), (1.33, 1.2, 2.67), (1.0, 0.9, 2.67))
    b = [
        Box("Head", (0, y + 1.6, 0), (0, y + 2.0, -0.35), (4.33, 3.67, 4.33)),
        Box("Skirt", (0, y + 0.8, 0), (0, y + 0.75, 0), (5.67, 1.67, 5.33), "Head"),
        Box("Eyes", (0, y + 3.6, -1.2), (0, y + 4.05, -1.4), (5.67, 2.0, 2.0), "Head"),
        Box("Mantle", (0, y + 3.2, 0.9), (0, y + 4.9, 3.5), (6.0, 5.0, 6.33), "Head"),
        Box("Dome", (0, y + 7.3, 3.4), (0, y + 7.55, 3.4), (4.33, 0.8, 4.67), "Mantle"),
        Box("Bulb", (0, y + 4.7, 6.5), (0, y + 4.7, 6.9), (4.33, 3.33, 1.0), "Mantle"),
    ]
    for a, (ax, _) in OCTO.items():
        for sx, lr in ((-1, "L"), (1, "R")):
            x, z = {"A": (1.35, -2.2), "B": (2.3, -1.25), "C": (2.3, 1.25), "D": (1.35, 2.2)}[a]
            b += chain(f"Arm{a}{lr}", (sx * x, y + 0.8, z), ax if ax != "s" else ("r" if lr == "R" else "l"), seg, "Skirt", ov=0.5)
    n, wide = len(WEB) / PX, len(WEB[0]) / PX
    turned = [("".join(WEB[len(WEB) - 1 - i][j] for i in range(len(WEB)))) for j in range(len(WEB[0]))]  # hinge at column 0
    b += [Box("WebF", (0, y + 0.72, -2.3), (0, y + 0.72, -2.3 - n / 2), parent="Skirt", mask=WEB, plane="top", thick=0.4),
          Box("WebB", (0, y + 0.72, 2.3), (0, y + 0.72, 2.3 + n / 2), parent="Skirt", mask=WEB[::-1], plane="top", thick=0.4)]
    b += pair("Web", (2.4, y + 0.8, 0), (2.4 + n / 2, y + 0.8, 0), mask=turned, plane="top", thick=0.4, parent="Skirt")
    return b


def octo_skin(c, box, P):
    top, back, light = P["top"], P["back"], P["light"]
    if box[:-1] in P["arms"]:
        return arm_skin(c, box, P)
    if box.startswith("Web"):
        c.fill(mix(top, back, 0.35) if c.face == "top" else P["inner"])
        rim(c, P["masks"][box], light if c.face == "top" else mix(P["inner"], top, 0.5))
        return
    if box == "Skirt":
        c.fill(top)
        if c.face == "bottom":  # the mouth, in the middle of all the arms
            c.fill(P["inner"])
            m = c.w // 2
            c.rect(m - 3, c.h // 2 - 3, 6, 6, mix(P["inner"], back, 0.5))
            c.rect(m - 2, c.h // 2 - 2, 4, 4, (52, 26, 26))
        return
    c.fill(top)
    if c.face == "bottom":
        c.fill(mix(top, light, 0.4))
        return
    if box in ("Mantle", "Dome", "Bulb", "Head"):  # big dark blotches with pale freckles between them
        shapes = (["##..", "####", ".###"], [".##", "###", "##."], ["###", ".##"], ["##", "##", ".#"])
        for r, j in enumerate(range(-1, c.h, 5)):
            for i in range((r % 2) * 3 - 2, c.w, 7):
                a, b = i + c.rnd.randrange(3), j + c.rnd.randrange(2)
                for v, line in enumerate(c.rnd.choice(shapes)):
                    for u, ch in enumerate(line):
                        if ch == "#" and 0 <= a + u < c.w and 0 <= b + v < c.h:
                            c.put(a + u, b + v, back)
                if 0 <= i - 1 < c.w and 0 <= j + 3 < c.h:
                    c.put(i - 1, j + 3, light)
    if box == "Mantle" and c.side:
        c.row(-1, mix(top, light, 0.4))
    if box == "Head" and c.face == "front":  # the soft face under the eyes
        c.rect(3, 4, c.w - 6, c.h - 4, mix(top, light, 0.35))
        c.rect(5, 7, 3, 1, back)
    if box == "Eyes":
        c.fill(mix(top, back, 0.35))
        if c.face == "top":
            c.border(back)
        elif c.face in ("left", "right", "front"):
            c.row(0, back)


def octo_paint(c, box, P):
    octo_skin(c, box, P)
    if box == "Eyes":  # a level bar for a pupil, right round the corner of the eye
        eye_art(c, P)


def tentacle(a, lr, lifts, turns=(0, 0, 0), heading=None):
    """One octopus arm. lifts = up / down per box, turns = towards the back per box, heading = where the root
    points (0 = front, pi = back)."""
    sx = 1 if lr == "R" else -1
    d = (OCTO[a][1] if heading is None else heading) - OCTO_REST[a]
    pose = {}
    for k in range(3):
        yaw = -sx * ((d if k == 0 else 0) + turns[k])
        p = lifts[k]
        pose[f"Arm{a}{lr}{k + 1}"] = (p, yaw, 0) if a == "A" else (-p, yaw, 0) if a == "D" else (0, yaw, sx * p)
    return pose


def webs(f, b, l, r):
    return {"WebF": (f, 0, 0), "WebB": (-b, 0, 0), "WebR": (0, 0, r), "WebL": (0, 0, -l)}


def octo_swim(t):
    """an umbrella: the skirt snaps shut and shoots it up and on, then opens slowly"""
    pose, lift = {}, {}
    for i, a in enumerate("ABCD"):
        for lr in "LR":
            ph = -0.28 * i + (0.25 if lr == "R" else 0)
            p1 = -0.30 - 0.62 * pulse(t, ph)
            p2 = -0.10 - 0.45 * pulse(t, ph - 1.0)
            p3 = 0.55 - 0.55 * pulse(t, ph - 2.0)
            pose.update(tentacle(a, lr, (p1, p2, p3), (0, 0.10 * s(t, ph), 0.22 * s(t, ph - 1.0)), OCTO[a][1] + (0.16 if a in "AB" else 0.06)))
            lift[a + lr] = p1
    pose.update(webs(lift["AL"] * 0.92, lift["DL"] * 0.92, lift["BL"] * 0.92, lift["BR"] * 0.92))
    pose.update({"Mantle": (0.10 + 0.09 * s(t, -0.8), 0.04 * s(t), 0), "Dome": (0, 0, 0), "Bulb": (0.10 * s(t, -1.6), 0, 0), "Eyes": (0.04 * s(t), 0, 0), "Skirt": (0.05 * s(t, 0.5), 0, 0)})
    return pose, (0.08 * s(t, 0.5), 2.1 + 0.55 * s(t, -0.5), 0.35 * s(t, 0.3), -0.16 + 0.07 * s(t, 0.6), 0.04 * s(t), 0.05 * s(t, 1.0))


def octo_chase(t):
    """gallops over the sand on its arm tips: the front four reach out and haul, the back four kick and stream"""
    pose, lift = {}, {}
    for i, a in enumerate("ABCD"):
        for lr in "LR":
            ph = (PI if lr == "R" else 0) - 1.5 * i
            reach, up = s(t, ph), s(t, ph + PI / 2)
            if a in "AB":
                lifts = (-0.12 + 0.46 * up, -0.38 + 0.42 * s(t, ph + PI / 2 - 0.9), 0.14 + 0.46 * s(t, ph + PI / 2 - 1.8))
                head = OCTO[a][1] - (0.05 if a == "A" else 0.18) - (0.22 if a == "A" else 0.46) * reach
            else:
                lifts = (-0.22 + 0.34 * up, -0.10 + 0.36 * s(t, ph + PI / 2 - 0.9), 0.10 + 0.50 * s(t, ph + PI / 2 - 1.8))
                head = OCTO[a][1] + 0.12 - (0.30 if a == "C" else 0.10) * reach
            pose.update(tentacle(a, lr, lifts, (0, 0.24 * s(t, ph - 1.0), 0.4 * s(t, ph - 1.9)), head))
            lift[a + lr] = lifts[0]
    pose.update(webs((lift["AL"] + lift["AR"]) / 2 - 0.1, (lift["DL"] + lift["DR"]) / 2 - 0.1, lift["BL"] * 0.6 - 0.1, lift["BR"] * 0.6 - 0.1))
    pose.update({"Mantle": (0.16 + 0.14 * s(2 * t, -1.0), 0.10 * s(t, -0.8), 0.10 * s(t, -0.8)), "Bulb": (0.16 * s(2 * t, -1.8), 0, 0),
                 "Eyes": (0.05 * s(2 * t), 0, 0), "Skirt": (0, 0.10 * s(t, 0.4), 0.07 * s(t))})
    return pose, (0.10 * s(t, 0.4), 1.35 + 0.42 * s(2 * t, 0.2), 0.4 * s(2 * t, 1.2), -0.20 + 0.08 * s(2 * t, 0.8), 0.08 * s(t, 0.6), 0.10 * s(t, 0.4))


def octo_idle(t):
    """stands on relaxed arms, tips curling and feeling about"""
    pose = {}
    for i, a in enumerate("ABCD"):
        for lr in "LR":
            ph = -1.1 * i + (1.7 if lr == "R" else 0)
            pose.update(tentacle(a, lr, (-0.42 + 0.04 * s(t, ph), 0.06 + 0.10 * s(t, ph - 0.9), 0.50 + 0.26 * s(t, ph - 1.8)), (0.04 * s(t, ph), 0.14 * s(t, ph - 1.0), 0.30 * s(t, ph - 2.0))))
    pose.update(webs(-0.42, -0.42, -0.40, -0.40))
    pose.update({"Mantle": (0.05 + 0.05 * s(t, -0.6), 0.04 * s(t, 0.4), 0), "Bulb": (0.05 * s(t, -1.4), 0, 0), "Eyes": (0.03 * s(t), 0.06 * s(t, 0.5), 0)})
    return pose, (0, -0.75 + 0.14 * s(t), 0, 0.02 * s(t, 0.7), 0.08 * s(t, 0.4), 0.02 * s(t, 1.5))


def octo_sleep(t):
    """a puddle: arms spread like a star on the floor, tips rolled up, the bag of a head sagging back"""
    b = s(t)
    pose = {}
    for i, a in enumerate("ABCD"):
        for lr in "LR":
            c_ = 1 if (i + (lr == "R")) % 2 else -1
            pose.update(tentacle(a, lr, (-0.02, 0.01, 0.03 + 0.03 * s(t, -0.8 * i)), (0.05 * c_, 0.38 * c_, (0.85 + 0.05 * s(t, -0.7 * i)) * c_)))
    pose.update(webs(-0.04, -0.04, -0.04, -0.04))
    pose.update({"Mantle": (0.30 + 0.045 * b, 0.05, 0.04), "Bulb": (0.06 + 0.05 * s(t, -0.7), 0, 0), "Eyes": (-0.10, 0, 0)})
    return pose, (0, -2.95 + 0.05 * b, 0, 0, 0, 0)


def octo_star(lifts, mantle=-0.2, front=None, turns=(0, 0, 0), skirt=0.0, heads=None):
    pose = {}
    for a in "ABCD":
        for lr in "LR":
            l_ = front if front and a in "AB" else lifts
            pose.update(tentacle(a, lr, l_, turns, (heads or {}).get(a)))
    w = lifts[0]
    f = (front or lifts)[0]
    pose.update(webs(f * 0.9, w * 0.9, f * 0.7, f * 0.7))
    pose.update({"Mantle": (mantle, 0, 0), "Bulb": (0, 0, 0), "Eyes": (0.12, 0, 0), "Skirt": (skirt, 0, 0)})
    return pose


def octo_wake(t):
    a, z = octo_sleep(0), octo_idle(0)
    jolt = (octo_star((-0.75, -0.35, 0.3), -0.18), (0, 1.9, 0.5, 0.10, 0, 0))
    crouch = (octo_star((0.10, -0.12, -0.06), 0.28), (0, -2.1, 0.3, -0.06, 0, 0))
    # up on its back arms with the skirt spread like a sail: as big as it can look
    big = (octo_star((-0.62, -0.10, 0.45), -0.30, front=(0.42, 0.30, 0.62), heads={"A": 0.42, "B": 1.10}), (0, 2.3, 0.8, 0.34, 0, 0))
    pose, root = lead(lambda q: keys(q, (0, a), (0.16, jolt, ease_out), (0.34, crouch), (0.52, big, back_out), (0.78, big), (1, z)), t, 0.02)
    w = tremble(t, 0.48, 0.92, 7.0)
    if w:
        shake = {}
        for i, k in enumerate("ABCD"):
            for lr in "LR":
                sx = 1 if lr == "R" else -1
                shake.update(tentacle(k, lr, (0.05 * w, 0.10 * w * sx, 0.28 * w), (0.0, 0.12 * w, 0.30 * w), OCTO_REST[k]))
        pose = add(pose, shake, {"Mantle": (0.05 * w, 0.10 * w, 0), "Bulb": (0, 0.1 * w, 0), "Eyes": (0, 0.05 * w, 0)})
    return pose, root


def octo_attack(t):
    """rears back with every arm thrown open, drops on the thief, and the arms wrap round from all sides"""
    rest = octo_idle(0)
    rear = (octo_star((-0.55, 0.15, 0.55), -0.25, front=(0.78, 0.35, 0.55), heads={"A": 0.55, "B": 1.30}), (0, 1.8, 1.9, 0.44, 0, 0))
    pounce = (octo_star((-0.10, 0.10, 0.25), 0.25, front=(0.35, 0.05, -0.1), heads={"A": 0.35, "B": 0.85, "C": 1.8}), (0, 1.0, -2.0, -0.06, 0, 0))
    wrap = (octo_star((-0.30, -0.10, 0.2), 0.35, front=(0.22, -0.62, -0.95), turns=(0, -0.22, -0.35), heads={"A": 0.34, "B": 0.62, "C": 1.35, "D": 2.9}), (0, 1.0, -3.2, -0.34, 0, 0))
    pose, root = lead(lambda q: keys(q, (0, rest), (0.30, rear, ease_out), (0.37, rear), (0.45, pounce, ease_in), (0.52, wrap, ease_out), (0.80, wrap), (1, rest)), t, 0.02)
    if 0.5 < t < 0.85:
        k = 1 - (t - 0.5) / 0.35
        w = math.sin((t - 0.5) * TAU * 6)
        shake = {"Mantle": (0.10 * k * w, 0.16 * k * w, 0), "Bulb": (0.15 * k * w, 0, 0)}
        for a in "AB":
            for lr in "LR":
                shake.update(tentacle(a, lr, (0.06 * k * w, 0.10 * k * w, 0.14 * k * w), heading=OCTO_REST[a]))
        pose = add(pose, shake)
        root = root[:4] + (root[4] + 0.16 * k * w, root[5] + 0.08 * k * w)
    return pose, root


OCTO_CLIPS = ClipSet("OctopusClips", [
    ("Swim", "cycle", 1.7, octo_swim), ("Chase", "cycle", 0.74, octo_chase), ("Idle", "cycle", 3.4, octo_idle),
    ("Sleep", "cycle", 4.2, octo_sleep), ("Attack", "once", 1.0, octo_attack), ("Wake", "once", 1.4, octo_wake),
], {"Attack": 0.5})


# ================================================================================= CUTTLEFISH
SKIRT = [  # four pieces of the frill down each side (+X), column 0 = the body, front to back
    ["##.....", "####...", "#####..", "######.", "######.", "#######", "######.", "#######"],
    ["#######", "######.", "#######", "#######", "######.", "#######", "######.", "#######"],
    ["#######", "######.", "#######", "######.", "#######", "#######", "######.", "#######"],
    ["########", "#######.", "########", "#######.", "#######.", "######..", "#####...", "####....", "##......"],
]
CUTTLE_ARMS = {}
for _n, _in in (("Up", ("bottom",)), ("Mid", None), ("Low", ("top",))):
    for _s in "LR":
        CUTTLE_ARMS[_n + _s] = ("f", _in or (("right",) if _s == "L" else ("left",)), 2)
CUTTLE_ARMS["TentL"] = CUTTLE_ARMS["TentR"] = ("f", (), 2)
CUT_OUT = {"Up": (0.45, 0.9), "Mid": (1.0, 0.0), "Low": (0.55, -0.85), "Tent": (0.5, -0.4)}


def cuttlefish():
    cy = 3.6
    b = [
        Box("Body", (0, cy, 0), (0, cy, 1.3), (5.33, 3.0, 7.0)),
        Box("Hump", (0, cy + 1.3, 1.3), (0, cy + 1.65, 1.1), (4.0, 0.8, 6.0), "Body"),
        Box("Rear", (0, cy, 4.6), (0, cy - 0.05, 5.9), (3.67, 2.33, 3.0), "Body"),
        Box("Head", (0, cy, -2.0), (0, cy - 0.1, -3.2), (3.67, 2.67, 2.67), "Body"),
        Box("Eyes", (0, cy + 0.3, -3.1), (0, cy + 0.32, -3.2), (5.0, 2.33, 3.0), "Head"),
        Box("Siphon", (0, cy - 1.2, -2.0), (0, cy - 1.25, -2.8), (1.67, 0.8, 1.67), "Body"),
    ]
    b += pair("Frill1", (2.4, cy - 0.35, -0.9), (2.4 + 7 / 6, cy - 0.35, -0.85), mask=SKIRT[0], plane="top", thick=0.36, parent="Body")
    b += pair("Frill2", (2.4, cy - 0.35, 1.45), (2.4 + 7 / 6, cy - 0.35, 1.45), mask=SKIRT[1], plane="top", thick=0.42, parent="Body")
    b += pair("Frill3", (2.4, cy - 0.35, 3.75), (2.4 + 7 / 6, cy - 0.35, 3.75), mask=SKIRT[2], plane="top", thick=0.36, parent="Body")
    b += pair("Frill4", (1.6, cy - 0.35, 6.2), (1.6 + 8 / 6, cy - 0.35, 6.2), mask=SKIRT[3], plane="top", thick=0.42, parent="Rear")
    z = -4.1
    seg = ((1.33, 1.0, 2.5), (1.0, 0.67, 2.67))
    for name, x, y in (("Up", 0.72, 0.55), ("Mid", 1.35, -0.25), ("Low", 0.72, -0.90)):
        for sx, lr in ((-1, "L"), (1, "R")):
            b += chain(name + lr, (sx * x, cy + y, z), "f", seg, "Head", ov=0.45)
    for sx, lr in ((-1, "L"), (1, "R")):
        t = chain("Tent" + lr, (sx * 0.45, cy - 0.1, z), "f", ((0.6, 0.6, 4.0), (0.5, 0.5, 4.0)), "Head", ov=0.3)
        e = end_of(t, "f", 0.2)
        t.append(Box("Club" + lr, e, (e[0], e[1], e[2] - 8 / 6 + 0.25), parent=t[-1].name, mask=CLUB_SLIM, plane="top", thick=0.42))
        b += t
    return b


WAVE = [0, 1, 1, 2, 2, 1, 1, 0]


def cuttle_skin(c, box, P):
    top, back, belly, light, neon = P["top"], P["back"], P["belly"], P["light"], P["neon"]
    if box[:-1] in P["arms"]:
        arm_skin(c, box, P)
        axis, inner, n = P["arms"][box[:-1]]
        if not box.startswith("Tent") and c.face not in inner and c.face in ("left", "right"):
            for a in range(c.w):
                c.put(a, 0, neon if a % 3 else light, True)
        return
    if box.startswith("Club"):
        c.fill(P["inner"])
        c.stripes(P["sucker"], 2, 1, vertical=False)
        return
    if box.startswith("Frill"):
        right = box.endswith("R")
        for j in range(c.h):
            for i in range(c.w):
                o = i if right else c.w - 1 - i
                c.put(i, j, mix(P["fin"], P["finedge"], 0.09 * o) if j % 3 else mix(P["fin"], back, 0.4))
                if o == 1:
                    c.put(i, j, neon, True)
                if on_mask(P["masks"][box], i, j) and not on_mask(P["masks"][box], i + (1 if right else -1), j):
                    c.put(i, j, P["finedge"])
        return
    c.countershade(top, belly, 0.78)
    if box in ("Body", "Hump", "Rear", "Head"):  # zebra: wavy bars across the back, broken on the flanks
        if c.face == "top":
            for j in range(c.h):
                for i in range(c.w):
                    k = (j + WAVE[(i + 3) % 8]) % 6
                    if k < 3:
                        c.put(i, j, light if k == 0 else back)
        elif c.side:
            for i in range(c.w):
                for j in range(0, round(c.h * 0.72)):
                    k = (i + WAVE[(j + 2) % 8]) % 6
                    if k < 3:
                        c.put(i, j, light if k == 0 else back)
        elif c.face == "back":
            c.stripes(back, 4, 1, vertical=False)
    if box == "Head" and c.face == "front":
        c.fill(P["mouth"])
    if box == "Eyes":
        c.fill(top if c.face != "bottom" else belly)
        if c.face == "top":
            for j in range(c.h):
                for i in range(c.w):
                    k = (j + WAVE[(i + 3) % 8]) % 6
                    if k < 3:
                        c.put(i, j, light if k == 0 else back)
    if box == "Siphon":
        c.fill(belly)
        if c.face == "front":
            c.fill(back)


def cuttle_paint(c, box, P):
    cuttle_skin(c, box, P)
    if box == "Eyes" and c.side:  # the W pupil
        after_eyes(c, lambda: stamp(c, ["#..#..#", "##.#.##", ".##.##."], 1, 2, {"#": P["pupil"]}))


def ripple(t, amp, base=0.0, lag=1.35, cyc=1, flip_side=0.0, twist=0.25):
    """the frill: one wave that travels down both sides"""
    pose = {}
    for k in range(4):
        a = s(cyc * t, -lag * k)
        r = s(cyc * t, -lag * k + flip_side)
        v = s(cyc * t, -lag * k - 1.2)
        pose[f"Frill{k + 1}R"] = (twist * amp * v, 0, base + amp * r)
        pose[f"Frill{k + 1}L"] = (twist * amp * v, 0, -base - amp * a)
    return pose


FOLD = (-0.02, 3.0, -2.95)  # the feeding tentacles, folded away between the arms


def cut_arms(shape, t=0.0, amp=(0, 0), lag=1.0, alt=0.5, cyc=1, droop=0.0):
    pose = {}
    for i, name in enumerate(("Up", "Mid", "Low")):
        for sx, lr in ((-1, "L"), (1, "R")):
            ph = -0.8 * i + (alt if sx > 0 else 0)
            o = [shape[name][k] + amp[k] * s(cyc * t, ph - lag * k) for k in range(2)]
            g = [0.6 * amp[k] * s(cyc * t, ph + 1.4 - lag * k) for k in range(2)]
            p = limb(name + lr, CUT_OUT[name], o, g)
            p[name + lr + "1"] = (p[name + lr + "1"][0] - droop, p[name + lr + "1"][1], 0)
            pose.update(p)
    return pose


def cut_tent(a, b, c_, out=0.0):
    pose = {}
    for sx, lr in ((-1, "L"), (1, "R")):
        pose.update({f"Tent{lr}1": (a, -sx * out, 0), f"Tent{lr}2": (b, 0, 0), f"Club{lr}": (c_, 0, 0)})
    return pose


BUNCH = {"Up": (0.10, -0.42), "Mid": (0.26, -0.30), "Low": (0.18, 0.02)}


def cut_swim(t):
    pose = add(ripple(t, 0.42), cut_arms(BUNCH, t, (0.05, 0.16), droop=0.10), cut_tent(*FOLD),
               {"Rear": (0.05 * s(t, -1.2), 0.03 * s(t), 0), "Head": (0.05 * s(t, 0.6), 0.03 * s(t), 0), "Siphon": (0.1 * s(t), 0, 0)})
    return pose, (0, 0.20 * s(t, 0.4), 0.12 * s(t, 1.0), 0.04 * s(t, 1.4), 0, 0.03 * s(t, 0.8))


def cut_chase(t):
    """frill whirring in opposite waves, arms opening and shutting like a hand that can't wait"""
    snap = pulse(t, 0.4)
    shape = {"Up": (0.30 + 0.45 * snap, -0.35 - 0.2 * snap), "Mid": (0.30 + 0.40 * snap, -0.40 - 0.2 * snap), "Low": (0.25 + 0.35 * snap, -0.20 - 0.2 * snap)}
    pose = add(ripple(t, 0.62, 0.05, lag=1.5, flip_side=1.2, twist=0.4), cut_arms(shape, t, (0.10, 0.26), lag=1.1, alt=PI), cut_tent(-0.02, 3.0 - 0.25 * snap, -2.95 + 0.2 * snap),
               {"Rear": (0.08 * s(t, -1.0), 0.16 * s(t, -0.8), 0), "Head": (0.08 * s(t, 0.4), 0.12 * s(t, 0.6), 0), "Siphon": (-0.3 + 0.2 * s(t), 0, 0)})
    return pose, (0.14 * s(t, 2.0), 0.14 * s(2 * t), 0.4 * s(t, 0.9), -0.06 + 0.04 * s(2 * t, 0.5), 0.08 * s(t, 3.4), 0.16 * s(t, 0.5))


def cut_idle(t):
    pose = add(ripple(t, 0.24, 0.0, lag=1.2, cyc=2), cut_arms({"Up": (0.14, -0.30), "Mid": (0.32, -0.22), "Low": (0.20, 0.10)}, t, (0.06, 0.18), droop=0.18), cut_tent(*FOLD),
               {"Rear": (0.03 * s(t, -1.0), 0, 0), "Head": (0.04 * s(t, 1.0), 0.12 * s(t), 0), "Siphon": (0.08 * s(t), 0, 0)})
    return pose, (0, 0.16 * s(t), 0, 0.02 * s(t, 1.0), 0.02 * s(t), 0.03 * s(t, 1.7))


def cut_sleep(t):
    b = s(t)
    pose = add(ripple(t, 0.05, -0.16, lag=1.0), cut_arms({"Up": (0.10, -0.05), "Mid": (0.42, -0.35), "Low": (0.30, -0.35)}, t, (0.01, 0.03), droop=0.0), cut_tent(-0.24, FOLD[1], FOLD[2]),
               {"Rear": (0.04 + 0.02 * b, 0, 0), "Head": (-0.06 + 0.02 * b, 0, 0)})
    for n, d in (("Up", (-0.30, 0.12)), ("Mid", (-0.14, 0.14)), ("Low", (0.12, -0.02))):
        for lr in "LR":
            for k in range(2):
                box = f"{n}{lr}{k + 1}"
                pose[box] = (d[k], pose[box][1], 0)
    return pose, (0, -2.06 + 0.05 * b, 0, 0, 0, 0)


def cut_wake(t):
    a, z = cut_sleep(0), cut_idle(0)
    jolt = (add(ripple(0, 0, 0.55), cut_arms({"Up": (0.7, 0.2), "Mid": (0.7, 0.2), "Low": (0.4, 0.2)}), cut_tent(*FOLD), {"Rear": (-0.2, 0, 0), "Head": (0.22, 0, 0)}), (0, 0.8, 0.8, 0.12, 0, 0))
    low = (add(ripple(0, 0, -0.45), cut_arms({"Up": (0.05, -0.3), "Mid": (0.1, -0.3), "Low": (0.1, -0.2)}), cut_tent(*FOLD), {"Rear": (0.1, 0, 0), "Head": (-0.12, 0, 0)}), (0, 0.2, 0.6, -0.05, 0, 0))
    # the display: two arms straight up, the others fanned out, the frill standing up all round
    show = (add(ripple(0, 0, 0.72), cut_arms({"Up": (1.18, 0.22), "Mid": (1.0, 0.25), "Low": (0.55, 0.2)}), cut_tent(*FOLD), {"Rear": (-0.18, 0, 0), "Head": (0.12, 0, 0)}), (0, 1.5, 0.4, 0.26, 0, 0))
    pose, root = lead(lambda q: keys(q, (0, a), (0.15, jolt, ease_out), (0.34, low), (0.5, show, back_out), (0.78, show), (1, z)), t, 0.02)
    k = math.sin(max(0.0, min(1.0, (t - 0.45) / 0.5)) * PI)
    if k > 0:  # a shimmer runs down the raised frill
        pose = add(pose, scale(ripple((t * 5) % 1, 0.30, lag=1.6), k), scale(cut_arms({"Up": (0, 0), "Mid": (0, 0), "Low": (0, 0)}, (t * 6) % 1, (0.06, 0.20)), k))
    return pose, root


def cut_attack(t):
    """opens like a flower, the two hidden tentacles shoot out of the middle, everything snaps back shut"""
    rest = cut_swim(0)
    bloom = (add(ripple(0, 0, 0.6), cut_arms({"Up": (1.05, 0.30), "Mid": (1.0, 0.30), "Low": (0.75, 0.30)}), cut_tent(-0.10, 2.4, -2.3), {"Rear": (0.12, 0, 0), "Head": (0.12, 0, 0)}), (0, 0.4, 1.8, 0.12, 0, 0))
    shoot = (add(ripple(0, 0, -0.4), cut_arms({"Up": (0.85, 0.15), "Mid": (0.85, 0.2), "Low": (0.6, 0.2)}), cut_tent(0.0, 0.0, 0.0, 0.05), {"Rear": (-0.05, 0, 0), "Head": (0.0, 0, 0)}), (0, 0.1, -1.4, -0.02, 0, 0))
    shut = (add(ripple(0, 0, -0.5), cut_arms({"Up": (0.10, -0.55), "Mid": (0.16, -0.62), "Low": (0.12, -0.55)}), cut_tent(0.05, 1.3, -1.6), {"Rear": (0.05, 0, 0), "Head": (-0.10, 0, 0)}), (0, 0, -3.0, -0.08, 0, 0))
    folded = (dict(shut[0], **cut_tent(*FOLD)), shut[1])
    pose, root = keys(t, (0, rest), (0.30, bloom, ease_out), (0.36, bloom), (0.45, shoot, ease_out), (0.52, shut, ease_in), (0.62, folded), (0.80, folded), (1, rest))
    if 0.5 < t < 0.85:
        k = 1 - (t - 0.5) / 0.35
        w = math.sin((t - 0.5) * TAU * 6)
        pose = add(pose, {"Head": (0.05 * k * w, 0.28 * k * w, 0), "Rear": (0, -0.2 * k * w, 0)}, scale(ripple((t * 6) % 1, 0.3), k))
        root = root[:5] + (root[5] + 0.14 * k * w,)
    return pose, root


CUTTLE_CLIPS = ClipSet("CuttlefishClips", [
    ("Swim", "cycle", 1.6, cut_swim), ("Chase", "cycle", 0.6, cut_chase), ("Idle", "cycle", 3.2, cut_idle),
    ("Sleep", "cycle", 4.0, cut_sleep), ("Attack", "once", 1.0, cut_attack), ("Wake", "once", 1.4, cut_wake),
], {"Attack": 0.5})


# ================================================================================= THE WATCHER
def halo_mask(n=41):
    """a rising sun of thorns behind the head, joined to it by three spokes"""
    m = (n - 1) / 2
    rows = []
    for j in range(int(m) + 10):  # cut off level with the underside of the head: it lies on the floor asleep
        r_ = ""
        for i in range(n):
            x, y = i - m, j - m
            r, a = math.hypot(x, y), math.atan2(y, x)
            k = (a / TAU * 12) % 1.0
            spike = 14.6 + max(0.0, 1 - abs(k - 0.5) * 3.6) * 6.4
            on = 11.8 <= r <= spike or (min(abs(x), abs(y)) < 1.6 and r < 14)
            r_ += "#" if on else "."
        rows.append(r_)
    return rows


W_ARMS = {"P": 0.42, "Q": 1.5, "R": 2.6}  # heading of the three pairs of long arms (0 = front)
WATCH_ARMS = {}
for _n in W_ARMS:
    for _s in "LR":
        WATCH_ARMS[f"Arm{_n}{_s}"] = ("d", {"P": ("back",), "Q": (("right",) if _s == "L" else ("left",)), "R": ("front",)}[_n], 3)
WATCH_ARMS["StalkL"] = WATCH_ARMS["StalkR"] = ("u", (), 3)


def watcher():
    y = 7.7  # the underside of the head
    b = [
        Box("Head", (0, y + 2.6, 0), (0, y + 3.0, 0), (6.0, 6.0, 4.67)),
        Box("Eyeball", (0, y + 3.0, -2.1), (0, y + 3.0, -2.55), (4.67, 4.67, 1.33), "Head"),
        Box("LidTop", (0, y + 5.4, -1.8), (0, y + 5.65, -2.5), (5.33, 0.9, 2.0), "Head"),
        Box("LidLow", (0, y + 0.6, -1.8), (0, y + 0.45, -2.4), (5.0, 0.8, 1.67), "Head"),
        Box("Bag", (0, y + 3.2, 2.0), (0, y + 3.4, 3.3), (4.67, 4.67, 2.67), "Head"),
        Box("Halo", (0, y + 3.0, 1.2), (0, y + 3.0 + (41 - 30) / 6, 1.35), parent="Head", mask=halo_mask(), plane="front", thick=0.5),
    ]
    seg = ((1.33, 1.33, 3.0), (1.0, 1.0, 3.0), (0.67, 0.67, 3.0))
    for n, (x, z) in {"P": (1.5, -1.2), "Q": (2.2, 0.3), "R": (1.3, 1.5)}.items():
        for sx, lr in ((-1, "L"), (1, "R")):
            b += chain(f"Arm{n}{lr}", (sx * x, y + 0.95, z), "d", seg, "Head")
    for sx, lr in ((-1, "L"), (1, "R")):
        b += chain("Stalk" + lr, (sx * 2.2, y + 5.6, 0.2), "u", ((1.0, 1.0, 2.0), (0.8, 0.8, 2.0), (1.67, 1.67, 1.67)), "Head", ov=0.4)
    return b


def great_eye(c, i, j, n, P):
    """black pool, gold iris with darker rays, a tall slit"""
    m = (n - 1) / 2
    for b in range(n):
        for a in range(n):
            x, y = a - m, b - m
            r = math.hypot(x, y)
            col = P["void"]
            if r > n / 2 + 0.25:
                col = P["top"]
            elif 2.0 < r <= n / 2 - 1.2:
                ang = math.atan2(y, x)
                col = P["iris2"] if r > n / 2 - 2.1 or math.sin(ang * 8) > 0.55 else P["iris"]
            if abs(x) < 1.1 and abs(y) < n / 2 - 1.6:
                col = P["void"]
            c.put(i + a, j + b, col, True)
    c.rect(i + 3, j + 2, 2, 2, (255, 255, 255), True)
    c.put(i + n - 4, j + n - 4, (255, 255, 255), True)


def watch_paint(c, box, P):
    top, back, void = P["top"], P["back"], P["void"]
    if box[:-1] in P["arms"]:
        arm_skin(c, box, {**P, "tipcol": None})
        seg = int(box[-1])
        if box.startswith("Arm") and seg == 3:  # the tips are dipped in ink
            for j in range(c.h):
                if j >= c.h - 4 or (j == c.h - 5 and c.w > 1):
                    for i in range(c.w):
                        if j >= c.h - 4 or i % 2:
                            c.put(i, j, void)
        if box.startswith("Stalk"):
            c.fill(top)
            if seg < 3:
                c.stripes(back, 2, 1, vertical=False)
            else:
                c.border(back)
        return
    if box == "Halo":
        c.fill(void)
        for j in range(c.h):
            for i in range(c.w):
                r = math.hypot(i - (c.w - 1) / 2, j - (c.w - 1) / 2)
                if 12.6 <= r < 13.7 or r > 18.6:
                    c.put(i, j, P["iris"], True)
        return
    c.fill(top)
    if box in ("LidTop", "LidLow"):
        c.fill(back)
        if c.face == "front":
            c.stripes(mul(back, 0.82), 3, 1, start=1)
            c.row(-1 if box == "LidTop" else 0, void)
        return
    if box == "Eyeball":
        c.fill(back)
        if c.face == "front":
            after_eyes(c, lambda: great_eye(c, 1, 1, 12, P))
        elif c.side:
            c.rect(0, 1, 2, c.h - 2, void)
        else:
            c.rect(1, 0, c.w - 2, 2, void)
        return
    if c.face == "bottom":
        c.fill(back)
        c.rect(c.w // 2 - 3, c.h // 2 - 2, 6, 4, void)
        return
    if box in ("Head", "Bag"):
        if c.side or c.face in ("back", "top"):  # shut eyes: a lid line with lashes, waiting to open
            shut = ["#.......#", ".##...##.", "...###...", ".#..#..#."]
            spots = {"Head": ((3, 7),), "Bag": ()}[box] if c.side else ((c.w // 2 - 4, 8),) if c.face == "top" else ((2, 5),)
            for i, j in spots:
                stamp(c, shut, i, j, {"#": P["ink"]})
        if c.side and box == "Head":
            c.col(-1, back)


def aim(name, lr, tilts, sides=(0, 0, 0), heading=None):
    """A Watcher arm that hangs down at rest. tilts = away from the middle per box (rises outwards), sides = round it."""
    h = W_ARMS[name] if heading is None else heading
    sx = 1 if lr == "R" else -1
    dx, dz = sx * math.sin(h), -math.cos(h)
    tx, tz = sx * math.cos(h), math.sin(h)
    return {f"Arm{name}{lr}{k + 1}": (-(dz * tilts[k] + tz * sides[k]), 0, dx * tilts[k] + tx * sides[k]) for k in range(3)}


def stalks(fwd, out, t=0.0, amp=0.0, cyc=1, alt=1.4):
    """fwd / out per box for the two eye stalks (they point up at rest)"""
    pose = {}
    for sx, lr in ((-1, "L"), (1, "R")):
        for k in range(3):
            ph = (alt if sx > 0 else 0) - 0.8 * k
            pose[f"Stalk{lr}{k + 1}"] = (-fwd[k] + amp * s(cyc * t, ph), amp * 1.6 * s(cyc * t, ph + 1.0) if k == 2 else 0, -sx * out[k] + amp * s(cyc * t, ph + 1.5))
    return pose


SNAKE = ((-0.25, 0.45, 0.35), (0.75, -0.45, -0.25))


def watch_arms(shape, t=0.0, amp=(0, 0, 0), lag=1.0, step=1.1, alt=0.6, cyc=1, side=0.6, back=0.0):
    pose = {}
    for i, n in enumerate("PQR"):
        for sx, lr in ((-1, "L"), (1, "R")):
            ph = -step * i + (alt if sx > 0 else 0)
            sh = shape[n] if isinstance(shape, dict) else shape
            pose.update(aim(n, lr, [sh[k] + amp[k] * s(cyc * t, ph - lag * k) for k in range(3)], [side * amp[k] * s(cyc * t, ph + 1.4 - lag * k) for k in range(3)]))
            p = pose[f"Arm{n}{lr}1"]
            pose[f"Arm{n}{lr}1"] = (p[0] - back, p[1], p[2])
    return pose


def watch_swim(t):
    """drifts upright without a sound; the arms trail and the stalks look round on their own"""
    pose = add(watch_arms((0.42, 0.10, 0.22), t, (0.12, 0.20, 0.32), lag=1.1, back=0.22), stalks(*SNAKE, t, 0.12),
               {"Halo": (0, 0, 0.10 * s(t)), "Bag": (0.05 * s(t, -0.8), 0, 0), "LidTop": (0.06 + 0.06 * s(t, 0.4), 0, 0), "LidLow": (-0.05 - 0.05 * s(t, 0.4), 0, 0)})
    return pose, (0, 0.40 * s(t), 0, -0.05 + 0.04 * s(t, 1.2), 0.05 * s(t, 0.5), 0.05 * s(t, 1.8))


def watch_chase(t):
    """scuttles at you like a hand, head cocking from side to side, never looking away"""
    pose = {}
    for i, n in enumerate("PQR"):
        for sx, lr in ((-1, "L"), (1, "R")):
            ph = (PI if sx > 0 else 0) + 2.1 * i
            up, sw = max(0.0, s(t, ph)), s(t, ph - PI / 2)
            pose.update(aim(n, lr, (0.80 + 0.42 * up, -0.62 + 0.55 * up, -0.28 - 0.35 * s(t, ph - 1.2)), (0.45 * sw * (1 if n != "R" else -1), 0.10 * sw, 0.2 * s(t, ph - 2.2))))
    pose = add(pose, stalks((0.55, 0.35, -0.75), (0.45, -0.25, -0.2), t, 0.20, 2),
               {"Halo": (0, 0, 0.24 * s(t)), "Bag": (0.12 * s(2 * t, -0.8), 0.08 * s(t), 0), "LidTop": (-0.03 + 0.05 * s(2 * t), 0, 0), "LidLow": (0.03, 0, 0)})
    cock = 0.24 * math.tanh(2.6 * s(t, 0.5))
    return pose, (0.20 * s(t, 0.4), -0.6 + 0.35 * s(2 * t, 0.3), 0.3 * s(2 * t, 1.1), -0.14 + 0.06 * s(2 * t), 0.06 * s(t, 1.0), cock)


def watch_idle(t):
    pose = add(watch_arms((0.55, -0.20, 0.30), t, (0.05, 0.12, 0.26), lag=1.1), stalks(*SNAKE, t, 0.18, 1, 2.6),
               {"Halo": (0, 0, 0.06 * s(t, 1.0)), "Bag": (0.04 * s(t, -0.8), 0, 0), "LidTop": (0.05 * s(t), 0, 0), "LidLow": (-0.05 * s(t), 0, 0)})
    return pose, (0, 0.18 * s(t), 0, 0.03 * s(t, 0.8), 0.14 * s(t), 0.05 * s(t, 2.0))


def turn(x, y, z):
    """CFrame.Angles as rows"""
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return times(times(((1, 0, 0), (0, cx, -sx), (0, sx, cx)), ((cy, 0, sy), (0, 1, 0), (-sy, 0, cy))), ((cz, -sz, 0), (sz, cz, 0), (0, 0, 1)))


def times(a, b):
    return tuple(tuple(sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)) for r in range(3))


def angles(m):
    """and back again"""
    return (math.atan2(-m[1][2], m[2][2]), math.asin(max(-1.0, min(1.0, m[0][2]))), math.atan2(-m[0][1], m[0][0]))


def lying(name, lr, drop, curls):
    """A Watcher arm laid out along the floor: drop = how far below level it points, curls = turns along the
    floor for the second and third box (worked out exactly, so the arm neither digs in nor floats)."""
    h, sx, f = W_ARMS[name], 1 if lr == "R" else -1, PI / 2 - drop
    dx, dy, dz = sx * math.sin(h) * math.sin(f), -math.cos(f), -math.cos(h) * math.sin(f)
    root = (math.atan2(-dz, -dy), 0.0, math.asin(dx))
    pose, world = {f"Arm{name}{lr}1": root}, turn(*root)
    for k, a in enumerate(curls):
        after = times(turn(0, a, 0), world)
        flip_ = tuple(zip(*world))  # its inverse
        pose[f"Arm{name}{lr}{k + 2}"] = angles(times(flip_, after))
        world = after
    return pose


def watch_sleep(t):
    """the head has sunk to the floor in a ring of its own arms; the stalks hang over like wilted flowers"""
    b = s(t)
    pose = {}
    for i, n in enumerate("PQR"):
        for sx, lr in ((-1, "L"), (1, "R")):
            c_ = 1 if (i + (sx > 0)) % 2 else -1
            pose.update(lying(n, lr, 0.055, (0.50 * c_, (0.75 + 0.05 * s(t, -0.8 * i)) * c_)))
    pose.update(stalks((0.55, 0.85, 0.95 + 0.05 * b), (0.35, 0.15, 0.0)))
    pose.update({"Halo": (0.02 * b, 0, 0), "Bag": (0.05 + 0.04 * b, 0, 0), "LidTop": (-0.06, 0, 0), "LidLow": (0.05, 0, 0)})
    return pose, (0, -7.62 + 0.06 * b, 0, 0.01 * b, 0, 0)


def watch_wake(t):
    a, z = watch_sleep(0), watch_idle(0)
    flat = watch_sleep(0)[0]
    peek = (dict(flat, **stalks((-0.1, 0.0, 0.1), (0.25, 0.0, 0.0))), (0, -7.4, 0, 0, 0, 0))
    look = (dict(flat, **add(stalks((-0.1, 0.1, 0.2), (0.2, 0.0, 0.0)), {"StalkL3": (0, 0.9, 0), "StalkR3": (0, -0.9, 0)})), (0, -7.2, 0, 0.03, 0, 0))
    rise = (add(watch_arms((1.55, 0.45, 0.40)), stalks((-0.2, 0.25, 0.4), (0.9, -0.2, -0.3)), {"Halo": (0, 0, 0.3), "LidTop": (0.30, 0, 0), "LidLow": (-0.30, 0, 0), "Bag": (-0.15, 0, 0)}), (0, 1.2, 0.4, 0.10, 0, 0))
    pose, root = keys(t, (0, a), (0.13, peek, back_out), (0.20, peek), (0.30, look), (0.38, look), (0.52, rise, back_out), (0.78, rise), (1, z))
    w = tremble(t, 0.48, 0.92, 8.0)
    if w:
        sh = {f"Arm{n}{lr}{k}": (0.05 * k * w, 0, 0.06 * k * w * (1 if lr == "R" else -1)) for n in "PQR" for lr in "LR" for k in (1, 2, 3)}
        pose = add(pose, sh, {"Halo": (0, 0, 0.12 * w), "StalkL2": (0, 0, 0.1 * w), "StalkR2": (0, 0, 0.1 * w)})
        root = root[:5] + (root[5] + 0.05 * w,)
    return pose, root


def watch_attack(t):
    rest = watch_idle(0)
    hand = {}
    for lr in "LR":
        hand.update(aim("P", lr, (1.75, 0.55, 0.35), heading=0.85))
        hand.update(aim("Q", lr, (1.85, 0.50, 0.35), heading=1.45))
        hand.update(aim("R", lr, (1.25, 0.25, 0.35), heading=2.3))
    opened = (add(hand, stalks((-0.45, -0.1, 0.5), (0.7, 0.2, 0.0)), {"Halo": (0, 0, 0.35), "LidTop": (0.32, 0, 0), "LidLow": (-0.32, 0, 0), "Bag": (0.1, 0, 0)}), (0, 0.8, 2.0, 0.24, 0, 0))
    reach = (add({**aim("P", "L", (1.55, 0.2, 0.1), heading=0.5), **aim("P", "R", (1.55, 0.2, 0.1), heading=0.5), **aim("Q", "L", (1.5, 0.2, 0.1), heading=1.0), **aim("Q", "R", (1.5, 0.2, 0.1), heading=1.0), **aim("R", "L", (0.9, 0.2, 0.2)), **aim("R", "R", (0.9, 0.2, 0.2))}, stalks((0.5, 0.2, -0.2), (0.4, 0, 0)), {"LidTop": (0.25, 0, 0), "LidLow": (-0.25, 0, 0)}), (0, 0.4, -2.0, -0.04, 0, 0))
    grab = {}
    for sx, lr in ((-1, "L"), (1, "R")):  # all six come round to the front and close
        grab.update(aim("P", lr, (1.28, -0.55, -0.75), heading=0.30))
        grab.update(aim("Q", lr, (1.20, -0.35, -0.60), heading=0.80))
        grab.update(aim("R", lr, (0.65, 0.15, 0.3)))
    shut = (add(grab, stalks((0.85, 0.35, -0.55), (0.25, -0.1, 0)), {"Halo": (0, 0, -0.2), "LidTop": (-0.10, 0, 0), "LidLow": (0.10, 0, 0)}), (0, 0.2, -3.2, -0.16, 0, 0))
    pose, root = lead(lambda q: keys(q, (0, rest), (0.30, opened, ease_out), (0.37, opened), (0.45, reach, ease_in), (0.52, shut, ease_out), (0.80, shut), (1, rest)), t, 0.02)
    if 0.5 < t < 0.85:
        k = 1 - (t - 0.5) / 0.35
        w = math.sin((t - 0.5) * TAU * 6)
        root = root[:3] + (root[3] + 0.04 * k * w, root[4] + 0.14 * k * w, root[5] + 0.20 * k * w)
        pose = add(pose, {f"Arm{n}{lr}{q}": (0.08 * k * w, 0, 0) for n in "PQ" for lr in "LR" for q in (2, 3)})
    return pose, root


WATCH_CLIPS = ClipSet("WatcherClips", [
    ("Swim", "cycle", 2.4, watch_swim), ("Chase", "cycle", 0.8, watch_chase), ("Idle", "cycle", 3.6, watch_idle),
    ("Sleep", "cycle", 4.4, watch_sleep), ("Attack", "once", 1.0, watch_attack), ("Wake", "once", 1.4, watch_wake),
], {"Attack": 0.5})


# ================================================================================= skins and the list
def pal(top, back, belly, **kw):
    base = {"top": top, "back": back, "belly": belly, "fin": top, "finedge": belly, "inner": belly, "sucker": (255, 248, 240), "mouth": mul(back, 0.6),
            "beak": (62, 40, 34), "light": mix(top, belly, 0.6)}
    return {**base, **kw}


GIANT = pal((214, 62, 56), (150, 28, 42), (255, 178, 156), inner=(255, 206, 190), tipcol=(236, 104, 84), finedge=(255, 176, 156), mark=giant_mark,
            eye=(1, *ROUND, {"b": (110, 16, 32), "k": (18, 14, 22), "s": (255, 255, 255)}))
HUMBOLDT = pal((128, 18, 52), (74, 8, 34), (226, 120, 140), inner=(248, 184, 192), tipcol=(214, 52, 78), flash=(255, 78, 66), finedge=(255, 150, 150), band=(255, 78, 66), mark=humboldt_mark,
               eye=(1, *SLY, {"b": (74, 8, 34), "k": (20, 10, 26), "s": (255, 255, 255)}))
COLOSSAL = pal((158, 32, 44), (84, 10, 26), (226, 116, 108), inner=(238, 160, 146), finedge=(206, 70, 74), scar=(236, 160, 150), hook=(255, 240, 200), mark=colossal_mark,
               eye=(2, ["bbbbb..", "kkkkbb.", "kkskk..", "kkkkk..", "kkkkk..", "kkkk...", "..gggg."], ["bbb", "kbb", "kk.", "kk.", "kk.", "k..", "gg."], {"b": (44, 4, 14), "k": (20, 8, 14), "s": (255, 255, 255), "g": (110, 250, 255)}))
VOID = pal((58, 20, 104), (26, 8, 54), (132, 66, 196), inner=(176, 104, 240), sucker=(236, 200, 255), tipcol=(168, 72, 232), finedge=(214, 120, 255), star=(255, 244, 255), nebula=(150, 70, 220), mark=star_mark,
           eye=(1, ["bbbb..", "vvvbb.", "kkvv..", "kkvv..", "vvv...", "......"], ["bbb", "vbb", "kv.", "kv.", "v..", "..."], {"b": (12, 2, 26), "v": (176, 70, 255), "k": (30, 4, 60)}))
ERROR = pal((40, 235, 120), (16, 18, 22), (255, 255, 255), inner=(226, 230, 236), sucker=(16, 18, 22), lid=(214, 220, 228))
OCTOPUS = pal((206, 74, 50), (152, 38, 36), (246, 170, 140), inner=(250, 196, 176), light=(246, 150, 112), tipcol=(226, 104, 74),
              eye=(1, [".....", "kkkk.", "kkkk.", "....."], ["....", "kkk.", "ksk.", "...."], {"k": (24, 12, 16), "s": (255, 255, 255)}))
CUTTLE = pal((172, 116, 156), (92, 48, 92), (240, 214, 230), light=(250, 232, 240), fin=(206, 160, 206), finedge=(255, 250, 255), inner=(244, 220, 232), neon=(70, 226, 224), band=(110, 62, 108), pupil=(20, 14, 30), mouth=(80, 34, 66))
WATCHER = pal((248, 248, 254), (206, 206, 220), (228, 228, 238), void=(16, 16, 22), iris=(255, 204, 72), iris2=(232, 140, 32), ink=(120, 120, 138), inner=(222, 222, 234), sucker=(120, 120, 138))


def mob(species, template, boxes, P, arms, painter, clips, studs, eyes, key=None):
    return Mob(species, template, boxes, prepare(boxes, P, arms), painter, clips, studs, eyes, key)


COLOSSAL_BOXES = squid(mantle=(6.67, 6.0, 6.67), rear=(5.0, 4.67, 4.0), tip=(2.67, 2.67, 2.33), head=(5.33, 4.33, 3.33), eyebar=(7.67, 3.67, 3.33), eye_y=1.06,
                       arm=((2.0, 2.0, 2.67), (1.67, 1.67, 2.33), (1.0, 1.0, 2.33)), crown=1.42, tent=((1.0, 1.0, 4.0), (0.9, 0.9, 3.33)), club=CLUB_HOOKS, fin=FIN_HEART,
                       fin_y=0.7, fin_z=-1.3, siphon=False, extra=[Box("Brow", (0, 8.25, -2.0), (0, 8.45, -2.4), (6.9, 0.8, 3.6), "Eyes")])
HUMBOLDT_BOXES = squid(mantle=(3.33, 3.33, 7.33), rear=(2.33, 2.33, 3.67), tip=(1.33, 1.33, 2.0), head=(3.0, 2.67, 2.67), eyebar=(4.33, 2.0, 2.33), eye_y=0.45,
                       arm=((1.0, 1.0, 2.33), (0.83, 0.83, 2.33), (0.67, 0.67, 2.0)), crown=0.8, tent=((0.5, 0.5, 3.67), (0.45, 0.45, 3.67)), club=CLUB_SLIM, fin=FIN_DIAMOND,
                       fin_y=0.4, fin_z=0.0, siphon=False,
                       extra=[Box("Flash", (0, 4.17, 3.0), (0, 4.17, 3.1), (3.5, 3.5, 0.67), "Mantle", glow=(255, 70, 64), light=14)])

MOBS = [
    mob("Giant Squid", "GiantSquid", squid(), GIANT, SQUID_ARMS, squid_skin, SQUID_CLIPS, 22.8, squid_eye(ring=(110, 16, 32))),
    mob("Humboldt Squid", "HumboldtSquid", HUMBOLDT_BOXES, HUMBOLDT, SQUID_ARMS, squid_skin, SQUID_CLIPS, 19.3,
        squid_eye(5, 4, front=2, white=(222, 255, 170), ring=(74, 8, 34))),
    mob("Colossal Squid", "ColossalSquid", COLOSSAL_BOXES, COLOSSAL, SQUID_ARMS, squid_skin, SQUID_CLIPS, 29.6,
        squid_eye(7, 7, j=2, white=(255, 206, 92), ring=(44, 4, 14)), {"h": "hook"}),
    mob("Singularity Squid", "SingularitySquid", singularity_boxes(), VOID, SQUID_ARMS, squid_skin, VOID_CLIPS, 27.2,
        squid_eye(6, 6, white=(246, 230, 255), ring=(12, 2, 26))),
    mob("404 Squid", "Squid404", error_boxes(), ERROR, SQUID_ARMS, error_paint, GLITCH_CLIPS, 20.4,
        [Eye("Head", 3, 5, 2, 3, face="front", white=(16, 18, 22), pupil=(16, 18, 22), shine=None)], {"k": "back", "w": "belly"}),
    mob("Giant Pacific Octopus", "GiantOctopus", octopus(), OCTOPUS, OCTO_ARMS, octo_paint, OCTO_CLIPS, 13.2,
        [Eye("Eyes", 0, 1, 5, 4, white=(255, 214, 96), pupil=(255, 214, 96), shine=None, ring=(110, 22, 26)),
         Eye("Eyes", 0, 1, 4, 4, face="front", white=(255, 214, 96), pupil=(255, 214, 96), shine=None, ring=(110, 22, 26))]),
    mob("Giant Cuttlefish", "GiantCuttlefish", cuttlefish(), CUTTLE, CUTTLE_ARMS, cuttle_paint, CUTTLE_CLIPS, 18.4,
        [Eye("Eyes", 1, 1, 7, 5, white=(255, 240, 170), pupil=(255, 240, 170), shine=None, ring=(92, 48, 92))]),
    mob("The Watcher", "TheWatcher", watcher(), WATCHER, WATCH_ARMS, watch_paint, WATCH_CLIPS, 12.9,
        [Eye("Eyeball", 1, 1, 12, 12, face="front", white=(16, 16, 22), pupil=(16, 16, 22), shine=None),
         *[Eye(f"Stalk{q}3", 1, 1, 3, 3, face="front", white=(255, 204, 72), pupil=(16, 16, 22), pupil_at=(1, 0), ring=(16, 16, 22)) for q in "LR"],
         *[Eye(f"ArmP{q}2", 0, 2, 3, 3, face="front", white=(255, 204, 72), pupil=(16, 16, 22), pupil_at=(1, 0), ring=(16, 16, 22)) for q in "LR"],
         *[Eye(f"ArmQ{q}1", 1, 2, 2, 3, white=(255, 204, 72), pupil=(16, 16, 22), pupil_at=(0, 0), ring=(16, 16, 22)) for q in "LR"]]),
]

if __name__ == "__main__":
    run("Cephalopods", MOBS, "mobs_cephalopods.py")
