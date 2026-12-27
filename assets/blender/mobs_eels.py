# The eel guardians as box-mobs (see boxlib.py): ten long swimmers on five body plans.
#   WolfEelClips      Wolf Eel, Taffy Eel                   heavy grandpa heads on thick, slow-rolling bodies
#   MorayEelClips     Moray Eel, Comet Eel                  gaping snake-like ambushers with a ribbon fin
#   ElectricEelClips  Electric Eel                          stiff body, rippling belly fin, a shock for an attack
#   GulperEelClips    Gulper, Pelican, Dark Matter Eel      a bucket mouth that balloons open on a whip body
#   OarfishClips      Oarfish, Static Oarfish               tall ribbons with a rippling fringe and a plume
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boxlib import *  # noqa: F401,F403


# ================================================================ building: a spine of overlapping boxes
class Build:
    """segs = [(name, pixels long, width, height)] from the neck to the last body box. The head hangs off the
    first, the second is the root. Every box reaches past its joints so bends never open a gap, and each is
    a little smaller than the one before so no two skins lie in the same plane.
    belly = height of the belly line, rise = how much it climbs per box, zf = where head and neck meet."""

    def __init__(self, segs, belly, zf, rise=0.07, mid=False, reach=0.19, jog=None):
        self.boxes, self.seg, self.off, self.zf = [], {}, {}, zf
        z, px0, prev = zf, 0, None
        first_y = belly + segs[0][3] / 2
        for i, (name, px, w, h) in enumerate(segs):
            ln = px / PX
            y = first_y if mid else belly + rise * i + h / 2
            dx, dy = (jog or {}).get(name, (0, 0))
            e = max(0.24, w * reach)
            jz = z + ln if i == 0 else z + ln / 2 if i == 1 else z
            parent = segs[1][0] if i == 0 else None if i == 1 else prev
            self.boxes.append(Box(name, (0, y, jz), (dx, y + dy, z + ln / 2), (w, h, ln + 2 * e), parent))
            self.seg[name] = dict(z=z, len=ln, px=px, x=dx, y=y + dy, w=w, h=h, top=y + dy + h / 2, low=y + dy - h / 2, i=i)
            self.off[name] = px0
            z, px0, prev = z + ln, px0 + px, name
        self.z_end, self.last, self.px_end = z, prev, px0
        self.y = first_y

    def add(self, *boxes):
        for b in boxes:
            self.boxes += b if isinstance(b, list) else [b]
        return self

    def fins(self, letter, height, up=True, thick=0.4, segs=None, sink=1, rows=None):
        """one strip of fin per body box, as a single ragged ribbon: height(g) = pixels tall at body column g"""
        for name, q in self.seg.items():
            if segs and name not in segs:
                continue
            hs = [max(1, round(height(self.off[name] + i))) + sink for i in range(q["px"])]
            top = max(hs)
            mask = ["".join("#" if top - j <= hh else "." for hh in hs) for j in range(top)]
            if not up:
                mask = mask[::-1]
            base = q["top"] - sink / PX + 0.04 if up else q["low"] + sink / PX - 0.04
            y = base + top / PX / 2 * (1 if up else -1)
            fin = f"{letter}{q['i']}"
            self.off[fin] = self.off[name]
            self.boxes.append(Box(fin, (q["x"], base, q["z"] + q["len"] / 2), (q["x"], y, q["z"] + q["len"] / 2), parent=name, mask=mask, thick=thick))
        return self

    def tail(self, mask, thick=0.6, lap=2, dy=0.0, name="Tail"):
        q = self.seg[self.last]
        self.off[name] = self.px_end - lap
        self.boxes.append(Box(name, (q["x"], q["y"] + dy, self.z_end), (q["x"], q["y"] + dy, self.z_end - lap / PX + len(mask[0]) / PX / 2),
                              parent=self.last, mask=mask, thick=thick))
        return self


# ================================================================ painting helpers
def each(c, off=0):
    """(i, j, a, b) for every pixel: a = pixels along the body, b = pixels down from the middle of the back,
    so a pattern runs on over the edges of a box and from one box to the next"""
    for j in range(c.h):
        for i in range(c.w):
            if c.side:
                yield i, j, off + i, c.P.get("_half", 5) + j
            elif c.face in ("top", "bottom"):
                yield i, j, off + j, int(abs(i - (c.w - 1) / 2))
            else:
                yield i, j, off, j


def ocelli(c, off, dark, ring, sa=6, sb=6, size=2, rows=1.0):
    """staggered eye-spots: a dark dab in a pale ring"""
    if c.face in ("bottom", "front", "back"):
        return
    for i, j, a, b in each(c, off):
        if c.side and j > c.h * rows:
            continue
        m = a // sa
        da, db = a % sa, (b + (m % 2) * (sb // 2)) % sb
        if da < size and db < size:
            c.put(i, j, dark)
        elif ring and (da < size and db in (size, sb - 1) or db < size and da in (size, sa - 1)) and not (c.side and j == 0):
            c.put(i, j, ring)


def helix(c, off, cols, starts=1, pitch=9.0):
    """candy stripes that wind around the body"""
    p = c.P["_dims"]
    W, H = p
    per = 2 * (W + H)
    for j in range(c.h):
        for i in range(c.w):
            a = i if c.side else j
            u = {"top": i, "right": W + j, "bottom": W + H + (c.w - 1 - i), "left": 2 * W + H + (c.h - 1 - j)}.get(c.face, i + j)
            k = (u / per * starts + (off + a) / pitch) % 1.0
            c.put(i, j, cols[int(k * len(cols))])


def swirl(c, ci, cj, cols, turn=2.6):
    """a lollipop swirl"""
    for j in range(c.h):
        for i in range(c.w):
            x, y = i - ci, j - cj
            k = (math.atan2(y, x) / TAU * 2 + math.hypot(x, y) / turn / 2) % 1.0
            c.put(i, j, cols[int(k * len(cols))])


def whole(c, colour):
    c.fill(colour)
    c.bright = {(i, j) for i in range(c.w) for j in range(c.h)}


SPINE = ("Neck", "Body", "S1", "S2", "S3", "S4", "S5", "S6")


# ================================================================ motion: whole-body poses
# A pose is written as the way every box of the spine points (yaw, pitch, roll from the head back), then
# solved into joint turns. solve() also holds the middle of the creature over its pivot, or lays it on the floor.
def Rx(a):
    return Matrix.Rotation(a, 3, "X")


def Ry(a):
    return Matrix.Rotation(a, 3, "Y")


def Rz(a):
    return Matrix.Rotation(a, 3, "Z")


class Rig:
    def __init__(self, chain, ground=()):
        self.chain, self.n, self.ground, self.mob = chain, len(chain), ground, None

    def use(self, mob):
        self.mob = mob
        order, left = [], list(mob.boxes)
        while left:  # parents first
            for b in list(left):
                if b.parent is None or b.parent in order:
                    order.append(b.name)
                    left.remove(b)
        self.order = [mob.box(n) for n in order]
        self.size = {n: Vector(mob.box(n).size).x * mob.box(n).size[1] * mob.box(n).size[2] for n in self.chain[1:-1]}
        self.rest = self.middle({}, (0,) * 6)[0]

    def fk(self, pose, root):
        T = {}
        for b in self.order:
            j = Vector(b.joint)
            if b.parent is None:
                T[b.name] = (Euler(root[3:], "ZYX").to_matrix(), j + Vector(root[:3]), b)
            else:
                R, p, pb = T[b.parent]
                T[b.name] = (R @ Euler(pose.get(b.name, (0, 0, 0)), "ZYX").to_matrix(), p + R @ (j - Vector(pb.joint)), b)
        return T

    def middle(self, pose, root):
        T = self.fk(pose, root)
        tot = sum(self.size.values())
        mid = Vector((0, 0, 0))
        for n, w in self.size.items():
            R, p, b = T[n]
            mid += (p + R @ Vector(b.offset)) * (w / tot)
        low = 1e9
        for n in self.chain[:-1] + list(self.ground):
            if n not in T:
                continue
            R, p, b = T[n]
            c = p + R @ Vector(b.offset)
            low = min(low, c.y - sum(abs(R[1][k]) * b.size[k] / 2 for k in range(3)))
        return mid, low


def st(yaw=0, pitch=0, roll=0, at=(0, 0, 0), floor=0.0, **turn):
    return {"yaw": yaw, "pitch": pitch, "roll": roll, "at": at, "floor": floor, "turn": turn}


def _list(v, n):
    return list(v) + [v[-1]] * (n - len(v)) if isinstance(v, (list, tuple)) else [v] * n


def plus(*states):
    n = max([len(q[k]) for q in states for k in ("yaw", "pitch", "roll") if isinstance(q[k], (list, tuple))] + [1])
    out = {k: [sum(col) for col in zip(*(_list(q[k], n) for q in states))] for k in ("yaw", "pitch", "roll")}
    out["at"] = tuple(sum(q["at"][k] for q in states) for k in range(3))
    out["floor"] = max(q["floor"] for q in states)
    out["turn"] = add(*(q["turn"] for q in states))
    return out


def lerp(a, b, k):
    n = 12
    out = {q: [x + (y - x) * k for x, y in zip(_list(a[q], n), _list(b[q], n))] for q in ("yaw", "pitch", "roll")}
    out["at"] = tuple(a["at"][i] + (b["at"][i] - a["at"][i]) * k for i in range(3))
    out["floor"] = a["floor"] + (b["floor"] - a["floor"]) * k
    names = set(a["turn"]) | set(b["turn"])
    z = (0, 0, 0)
    out["turn"] = {q: tuple(a["turn"].get(q, z)[i] + (b["turn"].get(q, z)[i] - a["turn"].get(q, z)[i]) * k for i in range(3)) for q in names}
    return out


def kf(t, *steps):
    """key poses: (time, state, easing into it)"""
    prev = steps[0]
    if t <= prev[0]:
        return prev[1]
    for q in steps[1:]:
        if t <= q[0]:
            return lerp(prev[1], q[1], (q[2] if len(q) > 2 else smooth)((t - prev[0]) / max(1e-6, q[0] - prev[0])))
        prev = q
    return prev[1]


def solve(rig, S):
    n = rig.n
    yaw, pitch, roll = (_list(S[k], n) for k in ("yaw", "pitch", "roll"))
    R = [Ry(yaw[i]) @ Rx(pitch[i]) @ Rz(roll[i]) for i in range(n)]
    pose = {k: tuple(v) for k, v in S["turn"].items()}
    for i, name in enumerate(rig.chain):
        if i == 2:
            continue
        par = i + 1 if i < 2 else i - 1
        e = (R[par].transposed() @ R[i]).to_euler("ZYX")
        x = pose.get(name, (0, 0, 0))
        pose[name] = (e.x + x[0], e.y + x[1], e.z + x[2])
    e = R[2].to_euler("ZYX")
    have = {b.name for b in rig.order}
    flat = {k: v for k, v in pose.items() if k in have}
    mid, low = rig.middle(flat, (0, 0, 0, e.x, e.y, e.z))
    d = rig.rest - mid + Vector(S["at"])
    lie = S["at"][1] - low
    y = d.y + (lie - d.y) * S["floor"]
    sink = (0.15 - low) - y  # a hover that would dip into the sand is pushed up, softly
    if S["floor"] < 1:
        y += (1 - S["floor"]) * 0.25 * math.log1p(math.exp(min(60.0, sink / 0.25)))
    return pose, (d.x, y, d.z, e.x, e.y, e.z)


def wave(n, t, a0, a1, k, ph=0.0, g=1.0):
    """headings of a wave running from head to tail; a0, a1 = swing at the head and at the tail (radians),
    k = radians of wave on the body"""
    return [(a0 + (a1 - a0) * (i / (n - 1)) ** g) * math.sin(TAU * t - k * i / (n - 1) + ph) for i in range(n)]


def ripple(t, letters, count, amp, k, turns=1, lean=0.0, ph=0.0):
    """fin strips rolling one after another"""
    return {f"{q}{i}": (0, 0, lean + amp * math.sin(TAU * t * turns - k * i + ph)) for q in letters for i in range(count)}


def bump(t, a, b):
    """0 -> 1 -> 0 between a and b"""
    return math.sin(max(0.0, min(1.0, (t - a) / (b - a))) * math.pi)


# ================================================================ shared silhouettes
def rows(text):
    r = [q for q in text.strip("\n").split("\n")]
    w = max(len(q) for q in r)
    return [q.ljust(w, ".") for q in r]


FAN = rows("""
..######..
.########.
##########
##########
.#########
.########.
...######.
.....###..
""")


# ================================================================ WOLF EEL and TAFFY EEL
def wolf_boxes():
    q = Build([("Neck", 7, 3.67, 3.9), ("Body", 8, 3.5, 3.7), ("S1", 7, 3.3, 3.45), ("S2", 7, 3.0, 3.1), ("S3", 7, 2.62, 2.7),
               ("S4", 7, 2.2, 2.3), ("S5", 7, 1.75, 1.85)], 0.75, -7.4)
    y, z = q.y, q.zf
    q.fins("F", lambda g: (2 if g < 3 else 3) + (g % 4 != 3), thick=0.42, segs=("Neck", "Body", "S1", "S2", "S3", "S4", "S5"))
    q.tail(rows("""
###........
#######....
#########..
###########
##########.
########...
####.......
"""), 0.7)
    q.add(Box("Head", (0, y, z), (0, y + 0.45, z - 1.55), (4.33, 4.0, 3.67), "Neck"),
          Box("Dome", (0, y + 2.3, z - 1.4), (0, y + 2.5, z - 1.35), (3.0, 1.33, 2.67), "Head"),
          Box("Brows", (0, y + 1.75, z - 2.6), (0, y + 1.95, z - 3.1), parent="Head", mask=rows("""
.####......####.
#######..#######
########.#######
..##........##..
"""), plane="front", thick=1.33),
          Box("Lip", (0, y - 0.4, z - 3.2), (0, y - 0.42, z - 3.75), (4.0, 1.33, 1.5), "Head"),
          Box("Jaw", (0, y - 1.2, z - 0.4), (0, y - 1.75, z - 2.8), (4.0, 1.6, 4.67), "Head"),
          Box("Teeth", (0, y - 1.0, z - 4.9), (0, y - 0.72, z - 4.86), parent="Jaw", mask=rows("""
.#......#.
.#.#..#.#.
##.####.##
"""), plane="front", thick=0.4),
          Box("Jowls", (0, y - 0.3, z - 0.9), (0, y - 0.8, z - 1.15), (5.1, 1.67, 1.67), "Head"))
    q.add(pair("Pec", (1.7, y - 0.7, z + 1.6), (1.7 + 1.6, y - 0.7, z + 2.3), mask=FAN, plane="top", thick=0.42, parent="Neck"))
    return q


def taffy_boxes():
    q = Build([("Neck", 7, 2.7, 2.8), ("Body", 8, 3.6, 2.9), ("S1", 7, 2.7, 3.5), ("S2", 7, 3.3, 2.5), ("S3", 7, 2.3, 3.0),
               ("S4", 7, 2.7, 1.9), ("S5", 7, 1.6, 2.2)], 0.75, -7.2, mid=True)
    y, z = q.y, q.zf
    q.tail(rows("""
......######
....########
..#########.
##########..
########....
##########..
..#########.
....########
......######
"""), 0.6)
    ruff = rows("""
.....##..##..##.....
..#.############.#..
.##################.
####################
.##################.
####################
####################
.##################.
####################
.##################.
..#.############.#..
.....##..##..##.....
""")
    q.add(Box("Head", (0, y, z), (0, y + 0.45, z - 1.65), (4.0, 3.67, 3.67), "Neck"),
          Box("Dome", (0, y + 2.0, z - 1.4), (0, y + 2.65, z - 1.6), (2.67, 1.33, 2.33), "Head"),
          Box("F1", (0, y + 3.2, z - 1.6), (0, y + 3.75, z - 1.6), (1.33, 1.33, 1.33), "Dome"),  # the cherry: wobbles like a fin
          Box("Brows", (0, y + 1.8, z - 2.5), (0, y + 1.8, z - 2.3), (4.5, 0.6, 2.0), "Head"),
          Box("Lip", (0, y - 0.2, z - 3.2), (0, y - 0.05, z - 3.7), (3.33, 1.33, 1.0), "Head"),
          Box("Jaw", (0, y - 1.0, z - 0.4), (0, y - 1.35, z - 2.6), (3.67, 1.33, 4.0), "Head"),
          Box("Teeth", (0, y - 0.7, z - 4.4), (0, y - 0.6, z - 4.36), parent="Jaw", mask=rows("""
.#.....#.
.##.#.##.
"""), plane="front", thick=0.33),
          Box("Jowls", (0, y, z + 0.35), (0, y + 0.1, z + 0.45), parent="Neck", mask=ruff, plane="front", thick=0.6))  # the wrapper ruff
    q.add(pair("Pec", (1.2, y - 0.4, z + 1.8), (1.2 + 1.35, y - 0.4, z + 2.3), mask=rows("""
...####.
.######.
########
####.###
#######.
.#####..
...####.
"""), plane="top", thick=0.42, parent="Neck"))
    return q


def half(P, box):
    d = P["dims"].get(box)
    P["_half"] = round(d[0] * PX) // 2 if d else 5
    P["_dims"] = (round(d[0] * PX), round(d[1] * PX)) if d else (9, 9)


def fan_rays(c, box, P, base, ray, edge):
    """pectoral fan: rays spreading from the body, a pale edge"""
    c.fill(base)
    right = box.endswith("R")
    for j in range(c.h):
        for i in range(c.w):
            x = i if right else c.w - 1 - i
            a = math.atan2(j - c.h * 0.45, x + 1.5)
            if int((a + 2) * 5) % 2 == 0 and x > 1:
                c.put(i, j, ray)
            if x >= c.w - 2:
                c.put(i, j, edge)


def paint_wolf(c, box, P):
    half(P, box)
    top, back, belly = P["top"], P["back"], P["belly"]
    off = P["off"].get(box, 0)
    if box in SPINE:
        c.countershade(top, belly, 0.72)
        if c.face == "top":
            c.rect(c.w // 2 - 1, 0, 2 + c.w % 2, c.h, back)
        thin = box in ("S4", "S5")
        ocelli(c, off, P["spot"], P["ring"], 7, 7, 2, 0.75 if not thin else 0.6)
    elif box == "Tail":
        c.fill(top)
        c.stripes(back, 3, 1, start=1)
        c.row(0, back)
    elif box[0] == "F" and box[1:].isdigit():
        c.fill(back)
        for i in range(c.w):
            if (off + i) % 4 == 1:
                for j in range(c.h):
                    c.put(i, j, P["spot"])
            c.put(i, next((j for j in range(c.h) if P["masks"][box][j][i] != "."), 0), P["ring"])
    elif box == "Head":
        c.countershade(top, mix(top, belly, 0.6), 0.6)
        if c.side:
            for i, j in ((7, 2), (8, 5), (9, 3), (6, 8), (9, 8), (8, 9)):  # liver spots
                c.put(i, j, P["spot"])
            for i, j in ((2, 9), (3, 9), (4, 9), (5, 8), (6, 7)):  # bags under the eyes
                c.put(i, j, back)
        elif c.face == "front":
            m = c.w // 2
            c.rect(m - 1, 1, 3, 1, back)  # frown lines, the ridge of the nose, two small nostrils
            c.rect(m, 2, 1, 2, back)
            c.rect(m - 1, 5, 3, 1, mix(top, belly, 0.5))
            c.rect(m - 3, 6, 1, 1, P["spot"])
            c.rect(m + 3, 6, 1, 1, P["spot"])
        elif c.face == "top":
            c.spots(P["spot"], 3, 2)
        elif c.face == "bottom":
            c.fill(P["mouth"])
    elif box == "Dome":
        c.fill(mix(top, belly, 0.12))
        if c.face == "top":
            c.rect(c.w // 2, 0, 1, c.h, back)
            c.rect(1, 2, 2, 2, P["spot"])
            c.rect(6, 4, 2, 2, P["spot"])
    elif box == "Brows":
        c.fill(P["hair"])
        for i in range(c.w):
            if c.rnd.random() < 0.4:
                c.put(i, -1, mul(P["hair"], 0.8))
    elif box == "Lip":
        c.fill(P["lip"])
        c.row(0, mix(top, P["lip"], 0.4))
        if c.face in ("front", "left", "right"):
            c.stripes(mul(P["lip"], 0.84), 3, 1, start=1, j0=2)
        if c.face == "bottom":
            c.fill(P["mouth"])
    elif box == "Jaw":
        c.fill(mix(top, belly, 0.7))
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 2, 3, 4, c.h - 4, P["tongue"])
        elif c.face != "bottom":
            c.rect(0, 0, c.w, 2, P["lip"])
            c.stripes(mix(top, belly, 0.35), 4, 1, start=2, j0=2)
    elif box == "Jowls":
        c.fill(mix(top, belly, 0.45))
        c.row(-1, mix(top, belly, 0.15))
        if c.side:
            c.put(1, 1, back)
            c.put(3, 2, back)
    elif box == "Teeth":
        whole(c, P["tooth"])
    elif box.startswith("Pec"):
        fan_rays(c, box, P, top if c.face == "top" else mix(top, belly, 0.5), back, P["ring"])
    else:
        c.fill(top)


def paint_taffy(c, box, P):
    half(P, box)
    a, b, w = P["orange"], P["pink"], P["cream"]
    off = P["off"].get(box, 0)
    if box in SPINE:
        helix(c, off, (a, a, w, b, b, w), 1, 12.0)
    elif box == "Head":
        if c.side:
            swirl(c, 6.5, 6.5, (a, a, mix(a, w, 0.55)), 4.0)
        elif c.face == "bottom":
            c.fill(P["mouth"])
        else:
            c.fill(a)
            if c.face == "top":
                swirl(c, c.w / 2, c.h / 2, (a, w, b, w), 4.6)
    elif box == "Dome":
        c.fill(w)
        if c.face != "top":
            for i in range(c.w):  # icing runs down
                if i % 3 != 1:
                    c.put(i, -1, b)
        else:
            c.speckle(b, 0.12)
            c.speckle(P["mint"], 0.1)
    elif box == "F1":
        c.fill(P["cherry"])
        c.put(1, 1, (255, 190, 200), True)
        c.put(1, 0, (255, 190, 200), True)
    elif box == "Brows":
        c.fill(b)
        c.row(0, mix(b, w, 0.5))
    elif box == "Lip":
        c.fill(b)
        c.row(0, mix(b, w, 0.45))
        if c.face == "bottom":
            c.fill(P["mouth"])
        if c.face == "front":
            c.put(3, 1, mul(b, 0.6))
            c.put(-4, 1, mul(b, 0.6))
    elif box == "Jaw":
        c.fill(a)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 1, 3, 3, c.h - 4, P["mint"])  # mint tongue
        elif c.face != "bottom":
            c.row(0, b)
            c.stripes(w, 4, 2, start=1, j0=1)
    elif box == "Teeth":
        whole(c, P["tooth"])
    elif box == "Jowls":  # the twisted end of a sweet wrapper
        for j in range(c.h):
            for i in range(c.w):
                x, y = i - (c.w - 1) / 2, j - (c.h - 1) / 2
                k = int((math.atan2(y, x) / TAU + 0.5) * 24)
                c.put(i, j, P["mint"] if k % 2 else mix(P["mint"], (255, 255, 255), 0.55))
                if math.hypot(x * 0.62, y) > 5.0:
                    c.put(i, j, (255, 255, 255))
    elif box == "Tail" or box.startswith("Pec"):
        side = box != "Tail"
        for j in range(c.h):
            for i in range(c.w):
                x = (i if box.endswith("R") else c.w - 1 - i) if side else i
                k = int((math.atan2(j - (c.h - 1) / 2, x + 2.0) + 2) * 6)
                c.put(i, j, P["mint"] if k % 2 else mix(P["mint"], (255, 255, 255), 0.55))
                if x >= c.w - 2:
                    c.put(i, j, (255, 255, 255))
                if not side and x < 2:
                    c.put(i, j, b)
    else:
        c.fill(a)


WR = Rig(["Head", "Neck", "Body", "S1", "S2", "S3", "S4", "S5", "Tail"], ("Jaw",))
WOLF_COIL = [0.35, 0.1, -0.3, -0.9, -1.55, -2.25, -2.95, -3.6, -4.1]


def wolf_swim(t, a=1.0):
    S = plus(
        st(wave(9, t, 0.14 * a, 0.80 * a, TAU * 0.98, 0.6), wave(9, t, 0.03, 0.06, TAU, 2.0), wave(9, t, 0.05 * a, 0.10, 3.0, -0.6),
           (0, 0.35 + 0.16 * s(2 * t), 0.10 * s(2 * t, 1.0))),
        st(Jaw=(-0.06 - 0.05 * s(t, 0.8), 0, 0), Brows=(0.05 * s(t, 1.4), 0, 0), Jowls=(0.10 * s(2 * t, -0.8), 0, 0.05 * s(t, -0.5)),
           PecL=(0.16 * s(t, 1.2), 0.10 + 0.22 * s(t, 0.4), 0.10 + 0.34 * a * s(t)), PecR=(0.16 * s(t, 1.2 + math.pi), -0.10 + 0.22 * s(t, 0.4), -0.10 + 0.34 * a * s(t)),
           **ripple(t, "F", 7, 0.24 * a, 0.95, ph=-0.6)))
    return S


def wolf_chase(t):
    snap = max(0.0, s(2 * t, 0.4)) ** 0.7
    S = plus(
        st(wave(9, t, 0.20, 1.02, TAU * 1.12, 0.6), [0.10 + 0.10 * s(2 * t), -0.10, -0.06, 0, 0, 0, 0, 0, 0], wave(9, t, 0.16, 0.12, 3.0, -0.6),
           (0, 0.5 + 0.30 * s(2 * t), 0.35 * s(2 * t, 1.2))),
        st(Jaw=(-0.18 - 0.52 * snap, 0, 0), Brows=(-0.30, 0, 0), Jowls=(0.28 * s(2 * t, -0.9), 0, 0.10 * s(t)),
           PecL=(0.2 * s(2 * t), -0.55, 0.15 + 0.5 * s(2 * t, 0.5)), PecR=(0.2 * s(2 * t), 0.55, -0.15 - 0.5 * s(2 * t, 0.5)),
           **ripple(t, "F", 7, 0.36, 1.1, ph=-0.6)))
    return S


def wolf_idle(t):
    b = s(t)
    base = [0.30, 0.10, -0.30, -0.75, -0.55, 0.15, 0.85, 1.05, 0.7]
    S = plus(
        st(base, [0.02, 0.34, 0.30, 0.10, 0, 0, 0, 0, 0], 0, (0, 0.45 + 0.14 * s(t, 0.5), 0), 1.0),
        st(wave(9, t, 0.10, 0.22, 3.4, 0.4), [0.05 * s(t, 1.2), 0.03 * b] + [0] * 7),
        st(Jaw=(-0.10 - 0.07 * s(t, 1.0) - 0.05 * s(2 * t), 0, 0), Brows=(0.10 * s(t, 0.5), 0, 0), Jowls=(0.06 * s(t, -0.5), 0, 0),
           PecL=(0.12 * s(t, 0.6), 0.10, -0.08 + 0.26 * s(t)), PecR=(0.12 * s(t, 0.6), -0.10, 0.08 - 0.26 * s(t)),
           **ripple(t, "F", 7, 0.14, 0.9)))
    return S


def wolf_sleep(t):
    b = s(t)
    return st(WOLF_COIL, [-0.22 + 0.025 * b, 0.20, 0.22 + 0.02 * b, 0.10, 0.02, 0, 0, 0, 0], [0.10, 0.05, 0, 0, 0, 0, 0, 0, 0], (0, 0.02 + 0.05 * b, 3.4), 1.0,
              Jaw=(-0.05 - 0.05 * b, 0, 0), Brows=(0.16 + 0.03 * b, 0, 0), Jowls=(0.05 * b, 0, 0),
              PecL=(0, 0.35, 0.40 + 0.04 * b), PecR=(0, -0.35, -0.40 - 0.04 * b),
              F0=(0, 0, 0.20), F1=(0, 0, 0.45), F2=(0, 0, 0.7), F3=(0, 0, 0.85 + 0.03 * b), F4=(0, 0, 0.9), F5=(0, 0, 0.9), F6=(0, 0, 0.9))


def coil_roar(rig, t, sleep, idle, jolt, roar, shake):
    """startle -> draw up -> threat display (shaking) -> on guard"""
    S = kf(t, (0, sleep(0)), (0.13, jolt, back_out), (0.30, lerp(jolt, roar, 0.35)), (0.47, roar, back_out), (0.80, roar), (1, idle(0)))
    k = bump(t, 0.43, 0.90)
    w = math.sin((t - 0.43) * TAU * 8)
    q = bump(t, 0.02, 0.22) * math.sin(t * TAU * 16) * 0.10
    return solve(rig, plus(S, scale_state(shake, k * w), st([q, 0, -q, 0, q, 0, -q, 0, q])))


def scale_state(S, f):
    return {"yaw": [v * f for v in _list(S["yaw"], 12)], "pitch": [v * f for v in _list(S["pitch"], 12)], "roll": [v * f for v in _list(S["roll"], 12)],
            "at": tuple(v * f for v in S["at"]), "floor": 0.0, "turn": scale(S["turn"], f)}


def strike(rig, t, rest, cock, lunge, bite, shake, when=(0.32, 0.45, 0.5, 0.80), turns=6):
    """wind-up -> strike -> jaws shut at 0.5 -> shakes its catch -> back"""
    a, b, c, d = when
    S = kf(t, (0, rest), (a, cock, ease_out), (b, lunge, ease_in), (c, bite, ease_in), (d, bite), (1, rest))
    k = 0.0 if t < c else (1 - (t - c) / (d + 0.08 - c)) if t < d + 0.08 else 0.0
    return solve(rig, plus(S, scale_state(shake, k * math.sin((t - c) * TAU * turns))))


def wolf_wake(t):
    jolt = st([0.3, -0.1, -0.45, -0.9, -1.4, -1.9, -2.5, -3.0, -3.3], [0.45, 0.35, 0.10, -0.1, -0.1, 0, 0, 0.1, 0.2], 0, (0, 1.6, 3.4), 1.0,
              Jaw=(-0.30, 0, 0), Brows=(0.55, 0, 0), PecL=(0, 0, -0.7), PecR=(0, 0, 0.7), Jowls=(-0.3, 0, 0))
    roar = st([0.0, 0.1, -0.1, -0.7, -1.0, -0.4, 0.5, 1.2, 1.4], [0.24, 0.92, 0.88, 0.50, 0.08, 0, 0, 0, 0], 0, (0, 0.25, -0.8), 1.0,
              Jaw=(-1.0, 0, 0), Brows=(-0.42, 0, 0), PecL=(-0.4, -0.2, -0.75), PecR=(-0.4, 0.2, 0.75), Jowls=(0.25, 0, 0))
    shake = st([0.16, 0.05, 0, 0.05, -0.05, 0.1, -0.1, 0.15, -0.3], 0, [0.12, 0.05, 0], Jowls=(0.2, 0, 0.1), Jaw=(0.07, 0, 0), PecL=(0, 0, 0.12), PecR=(0, 0, 0.12))
    return coil_roar(WR, t, wolf_sleep, wolf_idle, jolt, roar, shake)


def wolf_attack(t):
    rest = wolf_swim(0, 0.6)
    cock = st([0.1, 0.45, 0.75, 0.1, -0.75, -0.95, -0.2, 0.7, 1.0], [0.42, 0.50, 0.30, 0.05, 0, 0, 0, 0, 0], 0, (0, 0.8, 2.4), 0.0,
              Jaw=(-1.05, 0, 0), Brows=(-0.35, 0, 0), PecL=(0, 0.35, -0.6), PecR=(0, -0.35, 0.6), Jowls=(0.3, 0, 0))
    lunge = st([0, 0, 0.05, 0.08, -0.1, -0.12, 0.1, 0.25, -0.3], [0.10, 0.02, 0, 0, 0, 0, 0, 0, 0], 0, (0, 0.2, -2.6), 0.0,
               Jaw=(-1.0, 0, 0), Brows=(-0.35, 0, 0), PecL=(0, -0.7, 0.3), PecR=(0, 0.7, -0.3), Jowls=(-0.35, 0, 0))
    bite = st([0, 0, 0, 0.1, 0.05, -0.15, -0.1, 0.15, 0.35], [-0.24, -0.12, -0.02, 0, 0, 0, 0, 0, 0], 0, (0, 0.15, -3.2), 0.0,
              Jaw=(0.05, 0, 0), Brows=(-0.42, 0, 0), PecL=(0, -0.5, 0.2), PecR=(0, 0.5, -0.2), Jowls=(0.35, 0, 0))
    shake = st([0.55, 0.25, 0, -0.18, -0.25, 0.1, 0.35, 0.2, -0.4], 0, [0.22, 0.1, 0], Jowls=(0, 0, 0.25))
    return strike(WR, t, rest, cock, lunge, bite, shake)


def cs(name, rig, swim, chase, idle, sleep, attack, wake, secs, optional=()):
    f = lambda fn: (lambda t: solve(rig, fn(t)))
    return ClipSet(name, [("Swim", "cycle", secs[0], f(swim)), ("Chase", "cycle", secs[1], f(chase)), ("Idle", "cycle", secs[2], f(idle)),
                          ("Sleep", "cycle", secs[3], f(sleep)), ("Attack", "once", 1.0, attack), ("Wake", "once", 1.4, wake)], {"Attack": 0.5}, optional)


WOLF_CLIPS = cs("WolfEelClips", WR, wolf_swim, wolf_chase, wolf_idle, wolf_sleep, wolf_attack, wolf_wake, (1.8, 0.7, 3.2, 4.4),
                [f"F{i}" for i in range(7)])


# ================================================================ MORAY EEL and COMET EEL
MORAY_SEGS = [("Neck", 6, 2.6, 3.9), ("Body", 7, 2.48, 3.7), ("S1", 6, 2.32, 3.4), ("S2", 6, 2.14, 3.1), ("S3", 6, 1.94, 2.75),
              ("S4", 6, 1.7, 2.35), ("S5", 6, 1.44, 1.9)]


def moray_head(q):
    y, z = q.y, q.zf
    q.add(Box("Head", (0, y, z), (0, y + 0.55, z - 1.35), (2.95, 3.0, 3.33), "Neck"),
          Box("Snout", (0, y + 0.3, z - 2.8), (0, y + 0.35, z - 3.7), (2.2, 1.33, 2.2), "Head"),
          Box("Jaw", (0, y - 0.7, z - 0.4), (0, y - 1.02, z - 2.45), (2.15, 0.95, 4.5), "Head"))
    return y, z


def moray_boxes():
    q = Build(MORAY_SEGS, 0.75, -6.1)
    q.fins("F", lambda g: min(4.2, 1.5 + g * 0.3) + 0.7 * math.sin(g * 0.9), thick=0.4)
    q.tail(rows("""
####.....
#######..
########.
#########
#########
#########
########.
#######..
####.....
"""), 0.6)
    y, z = moray_head(q)
    q.add(pair("Fang", (0.85, y - 0.1, z - 4.0), (0.98, y - 0.72, z - 3.85), mask=rows("""
#.#..#
#.#...
#.....
"""), thick=0.36, parent="Snout"),
          Box("FangLow", (0, y - 0.6, z - 4.5), (0, y - 0.3, z - 4.42), parent="Jaw", mask=rows("""
#....#
#.##.#
"""), plane="front", thick=0.36),
          Box("Nostrils", (0, y + 1.0, z - 4.5), (0, y + 1.3, z - 4.45), parent="Snout", mask=rows("""
#...#
#...#
#...#
"""), plane="front", thick=0.4))
    return q


def comet_boxes():
    q = Build(MORAY_SEGS, 0.75, -6.1)
    q.fins("F", lambda g: [1, 2, 3, 5, 6, 3][int(g) % 6] * (0.62 + 0.38 * math.cos(g / 43 * 1.5)) + 0.4, thick=0.4)
    q.tail(rows("""
......###......
....#######....
..######..####.
#######........
########.......
###########....
#####.#########
########.......
#######........
..#######..###.
....########...
......####.....
"""), 0.6)
    y, z = moray_head(q)
    ze, ye = q.z_end, q.seg["S5"]["y"]
    q.add(Box("Crest", (0, y + 1.9, z - 1.6), (0, y + 3.05, z - 0.1), parent="Head", mask=rows("""
...........####
........#####..
......#####....
....######..##.
...##########..
.##########....
###########....
##########.....
"""), thick=0.6),
          Box("Core", (0, y + 1.9, z - 2.4), (0, y + 2.75, z - 2.4), parent="Head", mask=rows("""
...#...
..###..
#######
.#####.
.##.##.
.#...#.
"""), plane="front", thick=0.7, glow=(255, 236, 130), light=18),
          pair("Shard", (1.35, y + 0.2, z - 0.6), (1.35 + 1.0, y + 0.2, z + 0.65), mask=rows("""
##....
###...
.###..
.####.
..###.
..####
...###
...##.
....##
.....#
"""), plane="top", thick=0.6, parent="Head"),
          pair("Fang", (0.85, y - 0.1, z - 4.0), (0.98, y - 0.72, z - 3.85), mask=rows("""
#.#..#
#.#...
#.....
"""), thick=0.36, parent="Snout"),
          Box("StreamL", (-0.35, ye + 0.3, ze - 0.4), (-0.45, ye + 0.9, ze + 1.9), parent="S5", mask=rows("""
.......#######
..#######.....
#####.........
"""), thick=0.36, glow=(120, 236, 255)),
          Box("StreamR", (0.35, ye - 0.3, ze - 0.4), (0.45, ye - 0.9, ze + 1.9), parent="S5", mask=rows("""
#####.........
..#######.....
.......#######
"""), thick=0.36, glow=(255, 226, 130)))
    return q


def paint_moray(c, box, P):
    half(P, box)
    top, back, belly, pale = P["top"], P["back"], P["belly"], P["pale"]
    off = P["off"].get(box, 0)
    if box in SPINE:
        c.countershade(top, belly, 0.8)
        if c.face != "bottom":
            for i, j, a, b in each(c, off):  # leopard dabs: dark, with a pale heart
                m = a // 6
                da, db = a % 6, (b + (m % 2) * 3) % 6
                if c.side and j > c.h * 0.74:
                    continue
                if da < 4 and db < 4 and (da, db) not in ((0, 0), (3, 0), (0, 3), (3, 3)):
                    c.put(i, j, pale if 0 < da < 3 and 0 < db < 3 and (m + b // 6) % 2 == 0 else back)
    elif box == "Tail" or box[0] == "F" and box[1:].isdigit():
        m = P["masks"][box]
        c.fill(back)
        for i in range(c.w):
            col = [j for j in range(c.h) if m[j][i] != "."]
            for j in col:
                if (off + i) % 3 == 0:
                    c.put(i, j, mix(back, top, 0.55))
            c.put(i, col[0], pale)
            if box == "Tail":
                c.put(i, col[-1], pale)
        if box == "Tail":
            for j in range(c.h):
                if m[j][-1] != ".":
                    c.put(-1, j, pale)
    elif box == "Head":
        c.countershade(top, belly, 0.78)
        if c.side:
            for i, j in ((6, 1), (8, 3), (7, 6), (5, 7), (9, 6)):
                c.rect(i, j, 2, 1, back)
            c.rect(-2, 5, 1, 2, P["gill"])
        elif c.face == "bottom":
            c.fill(P["mouth"])
        elif c.face == "top":
            c.spots(back, 4, 2)
    elif box == "Snout":
        c.countershade(top, pale, 0.5, False)
        if c.face == "bottom":
            c.fill(P["mouth"])
            c.rect(2, 1, 1, c.h, P["gum"])
            c.rect(-3, 1, 1, c.h, P["gum"])
        elif c.face != "top":
            c.row(-1, P["gum"])
    elif box == "Jaw":
        c.fill(pale)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(2, 2, c.w - 4, c.h - 3, P["gum"])
        elif c.face != "bottom":
            c.row(0, P["gum"])
            if c.side:
                for i in range(1, 9, 2):
                    c.put(i, 0, P["tooth"], True)
    elif box.startswith("Fang"):
        whole(c, P["tooth"])
    elif box == "Nostrils":
        c.fill(P["tube"])
        c.row(0, mul(P["tube"], 0.7))
    else:
        c.fill(top)


def comet_tint(P, k):
    """white-hot ice at the head, sky blue, then deep night blue"""
    k = max(0.0, min(1.0, k))
    q = (P["ice"], P["sky"], P["blue"], P["night"])
    a = min(2, int(k * 3))
    return mix(q[a], q[a + 1], k * 3 - a)


def paint_comet(c, box, P):
    half(P, box)
    off = P["off"].get(box, 0)
    ice, sky, blue, night = P["ice"], P["sky"], P["blue"], P["night"]
    if box in SPINE:
        for i, j, a, b in each(c, off):
            k = a / 40 + (0.06 if b % 4 < 2 else -0.02)  # bands with a torn edge
            col = comet_tint(P, round(k * 7) / 7)
            if c.side and j < c.h * 0.8:  # streaks torn back along the flanks
                run = (a * 1 + (j * 7) % 13) % 13
                if j % 3 == 1 and run < 6:
                    col = mix(col, ice, 0.65)
            elif c.face == "bottom":
                col = mix(col, ice, 0.35)
            c.put(i, j, col)
        for _ in range(max(1, c.w * c.h // 40)):
            c.put(c.rnd.randrange(c.w), c.rnd.randrange(c.h), P["star"], True)
    elif box[0] == "F" and box[1:].isdigit():
        k = off / 43
        for j in range(c.h):
            for i in range(c.w):
                c.put(i, j, mix(ice, comet_tint(P, 0.35 + k * 0.6), min(1, j / max(1, c.h - 2))))
    elif box == "Tail":
        for j in range(c.h):
            for i in range(c.w):
                c.put(i, j, (night, blue, sky, ice, (255, 255, 255))[min(4, i // 3)])
    elif box in ("Crest", "ShardL", "ShardR"):
        for j in range(c.h):
            for i in range(c.w):
                k = i / c.w if box == "Crest" else j / c.h
                c.put(i, j, mix((255, 255, 255), sky, k))
                if (i + j) % 4 == 0:
                    c.put(i, j, mix(ice, sky, 0.6))
    elif box == "Head":
        c.fill(ice)
        for i, j, a, b in each(c):  # facets
            if (i + 2 * j) % 9 < 2:
                c.put(i, j, mix(ice, sky, 0.55))
            if (2 * i - j) % 13 == 0:
                c.put(i, j, (255, 255, 255))
        if c.face == "bottom":
            c.fill(P["mouth"])
        if c.side:
            c.row(-1, sky)
    elif box in ("Snout", "Jaw"):
        c.fill(mix(ice, (255, 255, 255), 0.5))
        inside = c.face == ("bottom" if box == "Snout" else "top")
        if inside:
            c.fill(P["mouth"])
            c.rect(2, 1, c.w - 4, c.h - 2, blue)
        elif c.face in ("left", "right", "front"):
            c.row(-1 if box == "Snout" else 0, sky)
            if box == "Snout" and c.face == "front":
                c.put(1, 1, blue)
                c.put(-2, 1, blue)
            if box == "Jaw" and c.side:
                for i in range(1, 9, 2):
                    c.put(i, 0, (255, 255, 255), True)
    elif box.startswith("Fang"):
        whole(c, (255, 255, 255))
    else:
        c.fill(sky)


MR = Rig(["Head", "Neck", "Body", "S1", "S2", "S3", "S4", "S5", "Tail"], ("Jaw",))


def streams(t, amp=1.0, turns=1):
    """the comet's ice crest, cheek shards and two trailing tails (the moray has none of them)"""
    return dict(Crest=(0.05 * amp * s(t * turns, -0.6), 0, 0.12 * amp * s(t * turns, -0.8)),
                ShardL=(0, 0.10 + 0.10 * amp * s(t * turns, -0.7), 0.08 * amp * s(t * turns)), ShardR=(0, -0.10 + 0.10 * amp * s(t * turns, -0.7), 0.08 * amp * s(t * turns)),
                StreamL=(0.12 * amp * s(2 * t * turns, -2.0), -0.16 + 0.42 * amp * s(t * turns, -TAU * 1.25), 0),
                StreamR=(0.12 * amp * s(2 * t * turns, -2.9), 0.16 + 0.42 * amp * s(t * turns, -TAU * 1.25 - 0.5), 0))


def moray_swim(t, a=1.0):
    return plus(st(wave(9, t, 0.16 * a, 0.92 * a, TAU * 1.2, 0.4), wave(9, t, 0.04, 0.08, TAU, 1.0), wave(9, t, 0.05, 0.14 * a, 3.6, -0.8),
                   (0, 0.35 + 0.14 * s(2 * t), 0.08 * s(2 * t, 0.6))),
                st(Jaw=(-0.26 - 0.10 * s(t, 0.6), 0, 0), **streams(t, a), **ripple(t, "F", 7, 0.30 * a, 1.0, ph=-0.8)))


def moray_chase(t):
    snap = max(0.0, s(2 * t, 0.2)) ** 0.6
    return plus(st(wave(9, t, 0.26, 1.10, TAU * 1.3, 0.4), [0.16 + 0.14 * s(2 * t, 0.4), -0.06, -0.05, 0, 0, 0, 0, 0, 0], wave(9, t, 0.22, 0.20, 3.6, -0.8),
                   (0, 0.55 + 0.26 * s(2 * t), 0.45 * s(2 * t, 1.0))),
                st(Jaw=(-0.22 - 0.62 * snap, 0, 0), **streams(t, 1.4), **ripple(t, "F", 7, 0.42, 1.1, ph=-0.8)))


def moray_idle(t):
    """a cobra in its hole: the front third stands up and sways, the mouth opens and shuts to breathe"""
    base = [0.0, 0.35, 0.55, 0.0, -0.85, -1.05, -0.25, 0.8, 1.2]
    return plus(st(base, [0.04, 0.62, 0.62, 0.30, 0.04, 0, -0.05, -0.18, -0.34], 0, (0, 0.40 + 0.10 * s(t, 0.7), 0), 1.0),
                st([0.20 * s(t, -0.5), 0.14 * s(t, -0.2), 0.10 * s(t)] + [0.05 * s(t, -0.6 * i) for i in range(1, 7)], [0.05 * s(t, 1.4), 0.05 * s(t, 0.7), 0.04 * s(t), 0, 0, 0, 0, 0, 0]),
                st(Jaw=(-0.30 - 0.17 * s(2 * t, 0.5), 0, 0), **streams(t, 0.45), **ripple(t, "F", 7, 0.14, 0.9)))


MORAY_COIL = [0.4, 0.1, -0.3, -0.85, -1.45, -2.05, -2.65, -3.2, -3.45]


def moray_sleep(t):
    b = s(t)
    lay = dict(Crest=(0.12, 0, 0.10 + 0.02 * b), ShardL=(0, 0.2, 0.05), ShardR=(0, -0.2, -0.05), StreamL=(0, -0.4 + 0.05 * b, 0), StreamR=(-0.20, -0.1 + 0.05 * s(t, -1), 0))
    return st(MORAY_COIL, [-0.26 + 0.03 * b, 0.22, 0.24 + 0.02 * b, 0.10, 0, 0, 0, 0, 0], [0.12, 0.05, 0, 0, 0, 0, 0, 0.35, 1.30], (0, 0.02 + 0.045 * b, 3.1), 1.0,
              Jaw=(-0.10 - 0.07 * b, 0, 0), F0=(0, 0, 0.25), F1=(0, 0, 0.5), F2=(0, 0, 0.8), F3=(0, 0, 0.95 + 0.03 * b), F4=(0, 0, 1.0), F5=(0, 0, 1.0), F6=(0, 0, 1.0), **lay)


OPEN = dict(Crest=(-0.30, 0, 0), ShardL=(0, -0.55, -0.2), ShardR=(0, 0.55, 0.2), StreamL=(0.2, -0.8, 0), StreamR=(-0.2, 0.8, 0))


def moray_wake(t):
    jolt = st([0.3, -0.2, -0.5, -0.9, -1.5, -2.1, -2.7, -3.1, -3.4], [0.55, 0.60, 0.25, -0.1, -0.15, 0, 0.1, 0.2, 0.3], 0, (0, 1.7, 3.2), 1.0, Jaw=(-0.4, 0, 0), **streams(0, 0.5))
    roar = st([0.0, 0.25, 0.45, -0.1, -0.9, -1.1, -0.2, 0.9, 1.3], [0.22, 0.98, 1.0, 0.60, 0.10, 0, -0.10, -0.30, -0.50], 0, (0, 0.3, -0.6), 1.0, Jaw=(-1.08, 0, 0), **OPEN)
    shake = st([0.20, 0.08, 0.03, 0, 0.06, -0.06, 0.1, -0.12, 0.3], 0, [0.15, 0.05], Jaw=(0.08, 0, 0), F0=(0, 0, 0.3), F1=(0, 0, -0.3), F2=(0, 0, 0.3), F3=(0, 0, -0.3), F4=(0, 0, 0.3), F5=(0, 0, -0.3), F6=(0, 0, 0.3))
    return coil_roar(MR, t, moray_sleep, moray_idle, jolt, roar, shake)


def moray_attack(t):
    """a snake's strike: folds into an S, then shoots out straight"""
    rest = moray_swim(0, 0.6)
    cock = st([0.0, 0.85, 1.15, 0.0, -1.15, -1.25, -0.2, 0.9, 1.2], [0.30, 0.55, 0.45, 0.10, 0, 0, 0, 0, 0], 0, (0, 0.8, 2.6), 0.0, Jaw=(-1.1, 0, 0), **OPEN)
    lunge = st([0, 0, 0.05, 0.05, -0.08, -0.05, 0.08, 0.2, -0.2], [0.14, 0.04, 0, 0, 0, 0, 0, 0, 0], 0, (0, 0.3, -2.4), 0.0, Jaw=(-1.05, 0, 0), **streams(0, 0))
    bite = st([0, 0, 0, 0.08, 0.04, -0.1, -0.1, 0.1, 0.3], [-0.20, -0.10, 0, 0, 0, 0, 0, 0, 0], 0, (0, 0.2, -3.0), 0.0, Jaw=(-0.05, 0, 0), **streams(0, 0))
    shake = st([0.5, 0.35, 0.05, -0.2, -0.3, 0.1, 0.4, 0.3, -0.5], 0, [0.6, 0.35, 0.1])  # rolls as it tugs, like a real moray
    return strike(MR, t, rest, cock, lunge, bite, shake, turns=6)


COMET_ONLY = ["Crest", "ShardL", "ShardR", "StreamL", "StreamR"]
MORAY_CLIPS = cs("MorayEelClips", MR, moray_swim, moray_chase, moray_idle, moray_sleep, moray_attack, moray_wake, (1.4, 0.6, 3.6, 4.2), COMET_ONLY)


# ================================================================ ELECTRIC EEL
def electric_boxes():
    q = Build([("Neck", 7, 3.55, 3.2), ("Body", 8, 3.4, 3.07), ("S1", 7, 3.22, 2.92), ("S2", 7, 3.0, 2.74), ("S3", 7, 2.72, 2.52), ("S4", 7, 2.4, 2.26), ("S5", 7, 2.02, 1.96)], 1.8, -7.6)
    q.fins("A", lambda g: min(4.4, (g - 6) * 0.5) - (0.9 if g % 3 == 0 else 0), up=False, thick=0.36, segs=("Body", "S1", "S2", "S3", "S4", "S5"))
    q.tail(rows("""
###.........
#######.....
##########..
############
############
############
##########..
##########..
########....
"""), 0.6, dy=-0.35)
    for name, n in (("Neck", 8), ("Body", 8), ("S1", 7), ("S2", 6), ("S3", 6), ("S4", 5)):  # glowing chevrons, one box each
        k = q.seg[name]
        wide = (n + 1) // 2 + 1
        m = ["." * min(j, n - 1 - j) + "##" + "." * (wide - 2 - min(j, n - 1 - j)) for j in range(n)]
        q.add(Box(f"Volt{k['i']}", (0, k["y"], k["z"] + k["len"] / 2), (0, k["y"] + 0.05, k["z"] + k["len"] / 2), parent=name, mask=m, thick=k["w"] + 0.24,
                  glow=(255, 232, 40), light=20 if name == "Body" else 0))
    y, z = q.y, q.zf
    zig = rows("""
.......##
......##.
.....##..
....####.
......##.
.....##..
....##...
..###....
###......
##.......
""")
    q.add(Box("Head", (0, y, z), (0, y + 0.15, z - 1.75), (4.2, 3.0, 4.0), "Neck"),
          Box("Snout", (0, y + 0.1, z - 3.5), (0, y + 0.1, z - 4.1), (3.5, 1.9, 1.2), "Head"),
          Box("Brow", (0, y + 1.4, z - 2.4), (0, y + 1.6, z - 2.2), (4.5, 0.67, 2.67), "Head"),
          Box("Jaw", (0, y - 0.9, z - 0.4), (0, y - 1.3, z - 2.75), (3.85, 1.15, 4.6), "Head"),
          Box("Teeth", (0, y - 0.8, z - 4.6), (0, y - 0.62, z - 4.72), parent="Jaw", mask=rows("""
#.#.##.#.#
"""), plane="front", thick=0.33))
    q.add(pair("Arc", (1.0, y + 1.75, z - 2.0), (1.0 + 1.25, y + 1.75 + 1.45, z - 2.0), mask=zig, plane="front", thick=0.5, parent="Head", glow=(130, 250, 255)))
    return q


def paint_electric(c, box, P):
    half(P, box)
    top, back, belly, volt = P["top"], P["back"], P["belly"], P["volt"]
    off = P["off"].get(box, 0)
    if box in SPINE:
        c.countershade(top, belly, 0.76)
        if c.face == "top":
            c.rect(c.w // 2 - 1, 0, 2 + c.w % 2, c.h, back)
            for j in range(c.h):
                if (off + j) % 6 < 2:
                    c.put(c.w // 2, j, volt, True)
        elif c.side:
            q = round(c.h * 0.76)
            for i in range(c.w):  # a hot seam between the dark back and the gold belly
                c.put(i, q - 1 + (1 if (off + i) % 4 < 2 else 0), volt, True)
    elif box[0] == "A" and box[1:].isdigit() or box == "Tail":
        m = P["masks"][box]
        c.fill(P["fin"])
        for i in range(c.w):
            col = [j for j in range(c.h) if m[j][i] != "."]
            if (off + i) % 3 == 0:
                for j in col:
                    c.put(i, j, mul(P["fin"], 0.78))
            c.put(i, col[-1], volt)
        if box == "Tail":
            c.rect(0, 0, 7, 5, top)
            c.rect(7, 2, 3, 2, top)
            c.rect(1, 3, 9, 1, volt, True)
    elif box == "Head":
        c.countershade(top, belly, 0.74)
        if c.side:
            for i, j in ((8, 3), (10, 2), (9, 5), (11, 4), (8, 7), (10, 7)):  # sensing pits
                c.put(i, j, P["pit"], True)
        elif c.face == "top":
            for i, j in ((2, 3), (4, 5), (2, 7), (4, 9)):
                c.put(i, j, P["pit"], True)
                c.put(-1 - i, j, P["pit"], True)
            c.rect(c.w // 2 - 1, 0, 2 + c.w % 2, c.h, back)
        elif c.face == "bottom":
            c.fill(P["mouth"])
    elif box == "Brow":
        c.fill(back)
        if c.face == "top":
            c.rect(c.w // 2 - 1, 1, 2 + c.w % 2, c.h - 2, volt, True)
        elif c.face != "bottom":
            c.row(-1, volt)
            c.bright |= {(i, c.h - 1) for i in range(c.w)}
    elif box == "Snout":
        c.countershade(top, belly, 0.7, False)
        if c.face == "front":
            c.rect(2, 1, 1, 2, back)
            c.rect(-3, 1, 1, 2, back)
        elif c.face == "bottom":
            c.fill(P["mouth"])
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 2, 3, 4, c.h - 4, P["gum"])
        elif c.face != "bottom":
            c.row(0, P["mouth"])
            if c.side:
                for i in range(1, 10, 2):
                    c.put(i, 0, P["tooth"], True)
            c.stripes(mul(belly, 0.86), 4, 1, start=2, j0=2)
    elif box == "Teeth":
        whole(c, P["tooth"])
    else:
        c.fill(top)


ER = Rig(["Head", "Neck", "Body", "S1", "S2", "S3", "S4", "S5", "Tail"], ("Jaw",))


def zag(t, ph=0.0):
    """a wave with sharp corners: movement in jerks"""
    k = (t + ph / TAU + 0.25) % 1.0
    v = 1 - 4 * abs(k - 0.5)
    return 0.75 * v + 0.25 * math.sin(TAU * t + ph)


def keel(t, amp, turns, lean=0.0):
    return {k: v for k, v in ripple(t, "A", 7, amp, 1.25, turns=turns, lean=lean).items() if k != "A0"}


def arcs(t, amp=0.3, turns=2, lean=0.15, spread=0.0):
    """the two lightning horns: lean back (+), spread apart (+), flicking out of step"""
    return dict(ArcL=(lean + amp * s(turns * t, 0.4), 0, spread + 0.6 * amp * s(turns * t, 1.3)), ArcR=(lean + amp * s(turns * t, 1.3), 0, -spread - 0.6 * amp * s(turns * t, 2.4)))


def electric_swim(t, a=1.0):
    """the real one holds its body almost straight and rows with the long fin under its belly"""
    S = plus(st(wave(9, t, 0.10 * a, 0.55 * a, TAU * 0.85, 0.3), wave(9, t, 0.03, 0.07, 4.0, 1.4), wave(9, t, 0.06, 0.10, 3.0), (0, 0.30 + 0.14 * s(t, 0.6), 0.10 * s(2 * t))),
             st(Jaw=(-0.07 - 0.05 * s(t, 0.8), 0, 0), Brow=(0.03 * s(t), 0, 0), **keel(t, 0.50 * a, 2), **arcs(t, 0.14, 2, 0.20)))
    return S


def electric_chase(t):
    snap = max(0.0, s(2 * t, 0.4)) ** 0.6
    yaw = [(0.20 + 0.80 * (i / 8)) * zag(t, 0.4 - TAU * 1.05 * i / 8) for i in range(9)]  # a lightning-bolt zigzag
    return plus(st(yaw, [0.12 + 0.10 * s(2 * t), -0.06, 0, 0, 0, 0, 0, 0, 0], [0.18 * zag(t, -0.6)] + [0.10 * zag(t, -0.6 - 0.4 * i) for i in range(8)], (0, 0.5 + 0.26 * abs(zag(t)), 0.4 * s(2 * t, 1.0))),
                st(Jaw=(-0.16 - 0.55 * snap, 0, 0), Brow=(-0.22, 0, 0), **keel(t, 0.60, 2), **arcs(t, 0.20, 2, 0.75, 0.10)))


def electric_idle(t):
    base = [0.0, -0.10, -0.25, -0.5, -0.35, 0.25, 0.85, 1.15, 1.0]
    return plus(st(base, [0.06, 0.20, 0.22, 0.10, 0, 0, -0.06, -0.12, -0.18], 0, (0, 1.05 + 0.16 * s(t), 0), 0.8),
                st(wave(9, t, 0.08, 0.20, 3.4), [0.05 * s(t, 1.0), 0.03 * s(t)] + [0] * 7, 0),
                st(Jaw=(-0.10 - 0.07 * s(t, 1.0), 0, 0), Brow=(0.06 * s(t, 0.5), 0, 0), **keel(t, 0.36, 3), **arcs(t, 0.10, 2, 0.05, 0.05)))


ELECTRIC_COIL = [0.3, 0.05, -0.3, -0.8, -1.4, -2.05, -2.75, -3.45, -4.1]


def electric_sleep(t):
    b = s(t)
    lay = {f"A{i}": (0, 0, 1.25 + 0.03 * b) for i in range(1, 7)}  # the belly fin folds flat to one side
    return st(ELECTRIC_COIL, [-0.18 + 0.02 * b, 0.14, 0.16 + 0.02 * b, 0.08, 0, 0, 0, 0, 0], [0.08, 0.04, 0, 0, 0, 0, 0, 0, 0], (0, 0.10 + 0.05 * b, 3.5), 1.0,
              Jaw=(-0.05 - 0.05 * b, 0, 0), Brow=(0.12, 0, 0), ArcL=(0.85 + 0.05 * b, 0, 0.25), ArcR=(0.85 + 0.05 * s(t, -0.7), 0, -0.25), **lay)


def buzz(t, amp):
    """the shock: the whole body rattles, every other box the other way"""
    w = math.sin(t * TAU * 15 + 0.6)
    return st([amp * w * (1 if i % 2 else -1) * (0.6 + 0.08 * i) for i in range(9)], [0.4 * amp * w * (1 if i % 2 else -1) for i in range(9)],
              ArcL=(2.0 * amp * w, 0, 1.5 * amp * w), ArcR=(-2.0 * amp * w, 0, 1.5 * amp * w), **{f"A{i}": (0, 0, 3 * amp * w * (1 if i % 2 else -1)) for i in range(1, 7)})


def electric_wake(t):
    jolt = st([0.2, -0.1, -0.4, -0.7, -1.2, -1.7, -2.2, -2.6, -2.8], [0.40, 0.30, 0.05, -0.15, -0.2, -0.1, 0, 0.1, 0.2], 0, (0, 1.9, 3.4), 1.0, Jaw=(-0.35, 0, 0), ArcL=(-0.35, 0, -0.35), ArcR=(-0.35, 0, 0.35), Brow=(0.35, 0, 0))
    # arches its back and shows every light it has
    roar = st([0.0, 0.0, 0.0, -0.35, -0.8, -0.7, 0.2, 1.1, 1.6], [0.34, 0.85, 0.72, 0.24, -0.10, -0.25, -0.45, -0.7, -0.9], 0, (0, 1.1, -0.6), 1.0, Jaw=(-0.95, 0, 0), ArcL=(-0.40, 0, 0.42), ArcR=(-0.40, 0, -0.42), Brow=(-0.28, 0, 0))
    S = kf(t, (0, electric_sleep(0)), (0.13, jolt, back_out), (0.30, lerp(jolt, roar, 0.35)), (0.47, roar, back_out), (0.80, roar), (1, electric_idle(0)))
    return solve(ER, plus(S, buzz(t, 0.05 * bump(t, 0.02, 0.22) + 0.085 * bump(t, 0.42, 0.90))))


def electric_attack(t):
    """bends tail towards head like the real one (that doubles the shock), whips straight, bites, then discharges"""
    rest = electric_swim(0, 0.6)
    cock = st([0.15, 0.45, 0.75, 0.75, 0.35, -0.45, -1.35, -2.1, -2.6], [0.30, 0.35, 0.20, 0, 0, 0, 0, 0, 0], 0, (0, 0.8, 2.2), 0.0, Jaw=(-0.95, 0, 0), ArcL=(-0.35, 0, 0.40), ArcR=(-0.35, 0, -0.40), Brow=(-0.25, 0, 0))
    lunge = st([0, 0, 0.04, 0.06, 0, -0.1, -0.05, 0.15, 0.4], [0.12, 0.02, 0, 0, 0, 0, 0, 0, 0], 0, (0, 0.3, -2.6), 0.0, Jaw=(-0.95, 0, 0), ArcL=(1.0, 0, 0), ArcR=(1.0, 0, 0), Brow=(-0.25, 0, 0))
    bite = st([0, 0, 0, 0.05, 0.05, 0, -0.05, -0.1, -0.15], [-0.18, -0.10, 0, 0, 0, 0, 0, 0, 0], 0, (0, 0.25, -3.2), 0.0, Jaw=(0.04, 0, 0), ArcL=(-0.30, 0, 0.30), ArcR=(-0.30, 0, -0.30), Brow=(-0.28, 0, 0))
    S = kf(t, (0, rest), (0.32, cock, ease_out), (0.45, lunge, ease_in), (0.5, bite, ease_in), (0.82, bite), (1, rest))
    return solve(ER, plus(S, buzz(t, 0.05 * bump(t, 0.12, 0.40) + (0.13 * (1 - (t - 0.5) / 0.36) if 0.5 < t < 0.86 else 0))))


ELECTRIC_CLIPS = cs("ElectricEelClips", ER, electric_swim, electric_chase, electric_idle, electric_sleep, electric_attack, electric_wake, (1.6, 0.7, 3.0, 4.0))


# ================================================================ GULPER, PELICAN and DARK MATTER EELS
WHIP = [("Neck", 5, 2.3, 2.5), ("Body", 6, 2.12, 2.3), ("S1", 5, 1.92, 2.08), ("S2", 5, 1.7, 1.84), ("S3", 5, 1.46, 1.58), ("S4", 5, 1.22, 1.32), ("S5", 5, 0.98, 1.06), ("S6", 5, 0.74, 0.82)]


def bucket(q, w, ln, deep, wall, front, floor=0.67):
    """the lower jaw: an open trough. wall / front = cut-outs of its side and front walls."""
    y, z = q.y, q.zf
    hinge = (0, y - 0.9, z - 0.3)
    yb = y - 0.9 - deep
    lw, hw = len(wall[0]) / PX, len(wall) / PX
    q.add(Box("Jaw", hinge, (0, yb, z - 0.15 - ln / 2), (w, floor, ln), "Head"),
          pair("Wall", (w / 2 - 0.2, yb, z - 0.2 - ln / 2), (w / 2 - 0.13, yb + hw / 2, z - 0.2 - ln + lw / 2), mask=wall, thick=0.5, parent="Jaw"),
          Box("Front", (0, yb, z - 0.15 - ln), (0, yb + len(front) / PX / 2 - 0.05, z - 0.1 - ln + 0.12), parent="Jaw", mask=front, plane="front", thick=0.56))
    return y, z, yb


def whip_tail(q, mask, glow, light=16, tip=(0.9, 0.9, 1.1)):
    q.tail(mask, 0.5)
    k = q.seg["S6"]
    ze = q.z_end - 2 / PX + len(mask[0]) / PX
    q.add(Box("Tip", (0, k["y"], ze - 0.3), (0, k["y"], ze - 0.4 + tip[2] / 2), tip, "Tail", glow=glow, light=light))


def gulper_boxes():
    q = Build(WHIP, 2.7, -4.6, mid=True)
    wall = rows("""
..................##
..............######
#.#.#.#.############
####################
####################
####################
####################
####################
.###################
""")
    front = rows("""
.#.#.#.#..#.#.#.#.
##################
##################
##################
##################
##################
.################.
""")
    y, z, yb = bucket(q, 5.4, 6.67, 1.95, wall, front)
    q.add(Box("Sag", (0, yb, z - 0.8), (0, yb - 0.5, z - 3.4), (4.3, 0.9, 5.0), "Jaw"),
          Box("Head", (0, y, z), (0, y + 0.35, z - 3.1), (4.45, 1.5, 6.5), "Neck"),
          Box("Cranium", (0, y + 1.0, z - 1.2), (0, y + 1.35, z - 1.1), (3.3, 1.2, 3.0), "Head"),
          Box("EyeBar", (0, y + 1.0, z - 5.0), (0, y + 1.5, z - 4.75), (4.0, 1.67, 2.33), "Head"),
          Box("Throat", (0, y, z - 0.4), (0, y - 1.05, z - 0.7), (4.7, 3.1, 0.9), "Head"),
          Box("Teeth", (0, y - 0.3, z - 6.1), (0, y - 0.6, z - 6.05), parent="Head", mask=rows("""
#.#.#..#.#.#
"""), plane="front", thick=0.33))
    whip_tail(q, rows("""
..##....
######..
########
######..
..##....
"""), (255, 96, 130))
    return q


def pelican_boxes():
    q = Build(WHIP, 3.0, -5.2, mid=True)
    wall = rows("""
.................####
..............#######
###...###############
#####################
#####################
#####################
#####################
.####################
""")
    front = rows("""
##############
##############
##############
##############
.############.
""")
    y, z, yb = bucket(q, 4.2, 7.0, 1.75, wall, front)
    q.add(Box("Sag", (0, yb, z - 0.8), (0, yb - 0.75, z - 3.5), (3.5, 1.4, 5.2), "Jaw"),
          Box("Head", (0, y, z), (0, y + 0.3, z - 3.4), (3.3, 1.2, 7.2), "Neck"),
          Box("Beak", (0, y + 0.3, z - 6.6), (0, y - 0.1, z - 7.15), (2.0, 1.9, 1.0), "Head"),
          Box("Cranium", (0, y + 0.9, z - 1.2), (0, y + 1.3, z - 1.35), (3.7, 2.5, 3.33), "Head"),
          Box("Throat", (0, y, z - 0.4), (0, y - 1.0, z - 0.7), (3.5, 3.0, 0.9), "Head"),
          Box("Tuft", (0, y + 2.3, z - 1.0), (0, y + 3.0, z + 0.5), parent="Cranium", mask=rows("""
.......####.
....######..
..#####.....
.#######.###
##########..
.#######....
"""), thick=0.6))
    whip_tail(q, rows("""
###.....
.#######
..###...
.#######
###.....
"""), (255, 160, 50), tip=(0.9, 1.4, 0.9))
    return q


def dark_boxes():
    q = Build(WHIP, 2.75, -4.9, mid=True)
    wall = rows("""
...................##
.#...#....#......####
.#..##...##..#..#####
.##.##..###.##.######
#####################
#####################
#####################
#####################
.####################
""")
    front = rows("""
#................#
##.....####.....##
###...######...###
##################
##################
##################
.################.
""")
    y, z, yb = bucket(q, 5.5, 7.0, 1.95, wall, front)
    horn = rows("""
.........###
......#####.
...#######..
#########...
#######.....
####........
""")
    q.add(Box("Sag", (0, yb, z - 0.8), (0, yb - 0.5, z - 3.6), (4.2, 0.95, 5.0), "Jaw"),
          Box("Head", (0, y, z), (0, y + 0.35, z - 3.25), (4.55, 1.5, 6.8), "Neck"),
          Box("Cranium", (0, y + 1.0, z - 1.2), (0, y + 1.5, z - 1.9), (3.5, 1.6, 4.2), "Head"),
          Box("Throat", (0, y, z - 0.4), (0, y - 1.05, z - 0.7), (4.7, 3.1, 0.9), "Head"),
          Box("Teeth", (0, y - 0.3, z - 6.4), (0, y - 0.75, z - 6.35), parent="Head", mask=rows("""
##..##..##..##
.#..#....#..#.
"""), plane="front", thick=0.4),
          Box("Core", (0, yb + 0.6, z - 2.8), (0, yb + 0.85, z - 3.2), (1.7, 1.7, 1.7), "Jaw", glow=(190, 100, 255), light=22))
    q.add(pair("Horn", (1.5, y + 1.7, z - 1.0), (1.5, y + 2.4, z + 0.5), mask=horn, thick=0.6, parent="Cranium"))
    shard = rows("""
...##
..###
.####
.###.
####.
""")
    for name in ("Body", "S1", "S2", "S3", "S4"):
        k = q.seg[name]
        q.add(Box(f"Shard{k['i']}", (0, k["top"] - 0.3, k["z"] + 0.8), (0, k["top"] + 0.45 - 0.03 * k["i"], k["z"] + 0.9), parent=name, mask=shard if k["i"] < 4 else shard[1:], thick=0.5))
    whip_tail(q, rows("""
##......###
.##..#####.
..#####....
###########
..#####....
.##..#####.
##......###
"""), (210, 130, 255), light=0, tip=(0.7, 0.7, 1.6))
    return q


def paint_gulper(c, box, P):
    half(P, box)
    top, back, belly, red = P["top"], P["back"], P["belly"], P["inside"]
    off = P["off"].get(box, 0)
    kind = P["kind"]
    skin = box in SPINE + ("Tail", "Cranium", "Head", "Sag", "EyeBar", "Beak")
    if box in SPINE:
        c.countershade(top, belly, 0.7, False)
        if c.face == "top":
            c.rect(c.w // 2 - (c.w + 1) % 2, 0, 2 - c.w % 2, c.h, back)
        if kind == "gulper" and c.side:  # the pale line of light organs along each side
            for i in range(c.w):
                if (off + i) % 4 < 2:
                    c.put(i, c.h // 2, P["dot"], True)
        if kind == "pelican":
            for i, j, a, b in each(c, off):
                if a % 10 < 3 and c.face != "bottom":
                    c.put(i, j, P["accent"] if a % 10 == 1 else mix(top, P["accent"], 0.45))
    elif box == "Tail":
        c.fill(top)
        for i in range(c.w // 2, c.w):
            for j in range(c.h):
                c.put(i, j, mix(top, P["dot"], (i - c.w // 2 + 1) / (c.w / 2)))
    elif box == "Head":
        c.countershade(top, belly, 0.8, False)
        if c.face == "bottom":
            c.fill(red)
            c.stripes(P["pleat"], 3, 1, start=1)
        elif c.face == "top":
            c.rect(c.w // 2 - 1, 0, 2, c.h, back)
        elif c.face == "front":
            c.row(-1, P["pleat"])
            if kind != "pelican":
                c.rect(3, 1, 1, 1, back)
                c.rect(-4, 1, 1, 1, back)
    elif box == "Cranium":
        c.countershade(top, mix(top, belly, 0.6), 0.75, False)
        if c.face == "top":
            c.rect(c.w // 2 - 1, 0, 2, c.h, back)
    elif box == "EyeBar":
        c.fill(top)
        if c.face == "front":
            c.rect(c.w // 2 - 1, 0, 2, c.h, back)
    elif box == "Beak":
        c.fill(P["accent"])
        c.row(0, mix(P["accent"], (255, 255, 255), 0.3))
        if c.face in ("front", "left", "right"):
            c.rect(0, c.h - 2, c.w, 2, mul(P["accent"], 0.6))
    elif box == "Tuft":
        for j in range(c.h):
            for i in range(c.w):
                c.put(i, j, mix(back, P["accent"], min(1.0, i / c.w * 1.35)))
    elif box == "Throat":
        c.fill(mix(top, belly, 0.5))  # seen from the side it is the jaw muscle
        if c.face in ("left", "right"):
            c.stripes(P["fold"], 3, 1, start=1, vertical=False)
        if c.face == "bottom":  # shows between gullet and jaw when the head is thrown back
            c.fill(red)
        if c.face == "front":
            c.fill(red)
            c.rect(2, 1, c.w - 4, c.h - 2, P["pleat"])
            c.rect(4, 2, c.w - 8, c.h - 4, P["gullet"])
    elif box in ("Jaw", "Sag"):
        c.fill(P["pouch"])
        if c.face == "top" or box == "Jaw" and c.face == "back":  # the back edge faces up when the mouth hangs open
            c.fill(red)
            c.stripes(P["pleat"], 3, 1, start=1)
        else:
            c.stripes(P["fold"], 3, 1, start=1, vertical=c.face in ("top", "bottom", "front", "back"))
    elif box in ("WallL", "WallR"):
        inner = (c.face == "right") == (box == "WallL")
        m = P["masks"][box]
        if inner:
            c.fill(red)
            c.stripes(P["pleat"], 3, 1, start=1)
        else:
            for j in range(c.h):
                c.row(j, mix(top, P["pouch"], max(0, min(1, (j - 2) / 3))))
            for j in range(4, c.h):
                if j % 3 == 1:
                    c.row(j, P["fold"])
        for i in range(c.w):
            j = next(q for q in range(c.h) if m[q][i] != ".")
            if kind == "gulper" and j == 2 and m[2][i] == "#" and i < 8:
                c.put(i, 2, P["tooth"], True)
            elif kind == "dark" and j < 4 and i < 15:
                for q in range(j, 4):
                    c.put(i, q, P["dot"] if q < 3 else P["accent"], True)
            else:
                c.put(i, j, P["lip"])
    elif box == "Front":
        c.fill(P["pouch"])
        if c.face == "back":
            c.fill(red)
            c.stripes(P["pleat"], 3, 1, start=1)
        else:
            for j in range(4, c.h, 3):
                c.row(j, P["fold"])
        n = 3 if kind == "dark" else 1 if kind == "gulper" else 0
        for j in range(n):
            for i in range(c.w):
                c.put(i, j, P["dot"] if kind == "dark" and j < 2 else P["tooth"] if kind != "dark" else P["accent"], True)
        c.row(n, P["lip"])
    elif box == "Teeth":
        whole(c, P["tooth"])
    elif box.startswith("Horn") or box.startswith("Shard"):
        for j in range(c.h):
            for i in range(c.w):
                k = (i / c.w + (c.h - j) / c.h) / 2
                c.put(i, j, back if k < 0.4 else P["accent"] if k < 0.72 else P["dot"], k >= 0.4)
    else:
        c.fill(top)
    if kind == "dark" and box in SPINE and c.face != "bottom":  # one long rift tears down each flank and over the tail
        for i, j, a, b in each(c, off):
            if c.side:
                r = round(c.h * 0.42 + (abs(a % 8 - 4) - 2) * min(1.0, c.h / 6))
                if j == r:
                    c.put(i, j, P["dot"], True)
                elif abs(j - r) == 1 and c.h > 3:
                    c.put(i, j, P["accent"], True)
        for q in range(1 + c.w * c.h // 60):
            c.put(c.rnd.randrange(c.w), c.rnd.randrange(c.h), P["star"], True)
    elif kind == "dark" and skin and c.face != "bottom":  # cracks with a bright heart, and far stars
        for q in range(max(1, c.w * c.h // 70)):
            i, j = c.rnd.randrange(c.w), c.rnd.randrange(max(1, c.h - 2))
            for step in range(3 + c.rnd.randrange(4)):
                c.put(min(c.w - 1, i), min(c.h - 1, j), P["dot"] if step in (1, 2) else P["accent"], True)
                if c.rnd.random() < 0.6:
                    i += 1
                else:
                    j += 1
        for q in range(max(1, c.w * c.h // 60)):
            c.put(c.rnd.randrange(c.w), c.rnd.randrange(c.h), P["star"], True)


GR = Rig(["Head", "Neck", "Body", "S1", "S2", "S3", "S4", "S5", "S6", "Tail"], ("Jaw", "Sag"))


def maw(k, puff=0.0, sag=0.0):
    """the mouth: k = 0 shut .. 1 ballooned open; puff = side walls blown outwards, sag = the pouch swinging down"""
    return dict(Jaw=(-1.25 * k, 0, 0), WallL=(0, 0, 0.15 * puff), WallR=(0, 0, -0.15 * puff), Sag=(-0.12 * sag, 0, 0))


def gulper_swim(t, a=1.0):
    k = 0.5 + 0.5 * s(t, 0.5)
    return plus(st(wave(10, t, 0.09 * a, 1.05 * a, TAU * 1.15, 0.2, 0.8), [0.06 + 0.10 * k, 0.02] + [0.05 * s(t, -0.7 * i) for i in range(8)], wave(10, t, 0.06, 0.1, 3.0),
                   (0, 0.35 + 0.16 * s(t, 1.4), 0.10 * s(t))),
                st(Tip=(0.3 * s(t, 1.0), 0.4 * s(t, 0.4 - TAU * 1.25), 0), **maw(0.10 + 0.20 * k, 0.5 * k, 0.5 * k)))


def gulper_chase(t):
    """trawls with the mouth agape and gulps twice a turn"""
    k = 0.62 + 0.38 * s(2 * t, 0.3)
    return plus(st(wave(10, t, 0.16, 1.22, TAU * 1.3, 0.2, 0.8), [0.18 + 0.30 * k, 0.08, 0, 0, 0, 0, 0, 0, 0, 0], wave(10, t, 0.18, 0.1, 3.0), (0, 0.6 + 0.24 * s(2 * t, 1.0), 0.5 * s(2 * t))),
                st(Tip=(0, 0.7 * s(t, -TAU * 1.4), 0), **maw(0.18 + 0.62 * k, k, k)))


def gulper_idle(t):
    """hangs there like an angler: the glowing tail tip is held up and dangled"""
    k = 0.5 + 0.5 * s(t, 0.9)
    base = [0.0, -0.12, -0.35, -0.75, -1.0, -0.75, -0.2, 0.5, 1.1, 1.4]
    return plus(st(base, [0.05, 0.05, 0.12, 0.12, 0, -0.25, -0.55, -0.85, -1.05, -1.1], 0, (0, 0.42 + 0.14 * s(t), 0), 0.8),
                st(wave(10, t, 0.10, 0.26, 3.2), [0.05 * k, 0.02, 0, 0, 0, 0.05 * s(t, -0.5), 0.07 * s(t, -0.9), 0.09 * s(t, -1.3), 0.12 * s(t, -1.7), 0.15 * s(t, -2.1)], 0),
                st(Tip=(0.35 * s(t, -2.5), 0.3 * s(2 * t), 0), **maw(0.06 + 0.10 * k, 0.6 * k, 0.4 * k)))


GULPER_COIL = [0.20, 0.10, -0.15, -0.60, -1.20, -1.80, -2.40, -2.90, -3.20, -3.40]  # the lamp ends up beside its cheek


def gulper_sleep(t):
    b = s(t)
    return st(GULPER_COIL, [-0.02 + 0.015 * b, 0.25, 0.60, 0.52, 0.22, 0.02, 0, 0, 0, 0], 0, (0, 0.03 + 0.03 * b, 3.6), 1.0,
              Tip=(-0.15 + 0.08 * b, 0, 0), **maw(0.05 + 0.03 * b, 0.35 + 0.35 * b, 0))


def gulper_wake(t):
    jolt = st([0.3, 0.0, -0.4, -0.9, -1.4, -1.9, -2.4, -2.9, -3.3, -3.6], [0.25, 0.10, -0.05, -0.1, -0.1, 0, 0.1, 0.2, 0.3, 0.4], 0, (0, 2.0, 3.4), 1.0, Tip=(0.6, 0, 0), **maw(0.30, 0.2, 0.2))
    # the balloon: the biggest mouth in the sea, with the lit tail held over it
    roar = st([0.0, 0.0, 0.0, -0.25, -0.5, -0.4, 0.0, 0.3, 0.4, 0.3], [0.72, 0.42, 0.30, 0.0, -0.45, -0.95, -1.4, -1.9, -2.35, -2.7], 0, (0, 0.2, -0.4), 1.0, Tip=(-0.4, 0, 0), **maw(1.05, 1.0, 1.0))
    shake = st([0.10, 0.03, 0, 0.03, -0.03, 0.05, -0.08, 0.12, -0.18, 0.25], 0, [0.10, 0.03], WallL=(0, 0, 0.04), WallR=(0, 0, 0.04), Sag=(0.04, 0, 0), Jaw=(0.05, 0, 0), Tip=(0, 0.5, 0))
    return coil_roar(GR, t, gulper_sleep, gulper_idle, jolt, roar, shake)


def gulper_attack(t):
    """lips shut and drawn back, then the mouth blows open round the prey, claps shut at 0.5 and swallows"""
    rest = gulper_swim(0, 0.6)
    cock = st([0.0, 0.25, 0.65, 0.2, -0.8, -1.1, -0.4, 0.6, 1.2, 1.2], [-0.10, -0.05, 0.10, 0.10, 0, 0, 0, 0, 0, 0], 0, (0, 0.6, 2.4), 0.0, Tip=(0, 0.5, 0), **maw(0.0, 0.0, 0.0))
    gape = st([0, 0, 0.1, 0.1, -0.15, -0.2, 0.0, 0.2, 0.3, 0.2], [0.70, 0.30, 0.05, 0, 0, 0, 0, 0, 0, 0], 0, (0, 0.5, -1.4), 0.0, Tip=(0, -0.5, 0), **maw(1.12, 1.0, 1.0))
    clap = st([0, 0, 0, 0.05, 0.05, -0.1, -0.15, 0.0, 0.2, 0.4], [-0.06, -0.04, 0, 0, 0, 0, 0, 0, 0, 0], 0, (0, 0.3, -3.2), 0.0, Tip=(0, 0.5, 0), **maw(0.0, 1.0, 0.6))
    gulp = st([0, 0, 0, 0.05, 0.05, -0.1, -0.15, 0.0, 0.2, 0.4], [0.34, 0.22, 0.02, 0, 0, 0, 0, 0, 0, 0], 0, (0, 0.5, -2.4), 0.0, Tip=(0, -0.5, 0), **maw(0.02, 0.2, 0.0))
    S = kf(t, (0, rest), (0.28, cock, ease_out), (0.43, gape, back_out), (0.5, clap, ease_in), (0.62, clap), (0.78, gulp), (0.86, gulp), (1, rest))
    k = max(0.0, 1 - (t - 0.5) / 0.3) if t > 0.5 else 0.0
    w = math.sin((t - 0.5) * TAU * 6)
    lump = [0.22 * math.exp(-((t - (0.62 + 0.035 * i)) / 0.035) ** 2) * (1 if i % 2 else -1) for i in range(10)]  # it goes down the neck
    return solve(GR, plus(S, scale_state(st([0.22, 0.06, 0, -0.06, -0.1, 0.05, 0.12, 0.1, -0.1, -0.3], 0, [0.22, 0.08], WallL=(0, 0, 0.05), WallR=(0, 0, 0.05)), k * w), st(0, lump)))


GULPER_CLIPS = cs("GulperEelClips", GR, gulper_swim, gulper_chase, gulper_idle, gulper_sleep, gulper_attack, gulper_wake, (1.9, 0.7, 3.4, 4.6))


# ================================================================ OARFISH and STATIC OARFISH
RIBBON = [("Neck", 8, 1.6, 3.7), ("Body", 9, 1.5, 3.56), ("S1", 9, 1.4, 3.36), ("S2", 9, 1.3, 3.1), ("S3", 9, 1.18, 2.8), ("S4", 9, 1.06, 2.44), ("S5", 8, 0.92, 2.0), ("S6", 8, 0.78, 1.56)]


def plume(w, h, rays, base):
    """a crest of curved filaments: rays = (foot column, sweep back in columns, height, tip size); base = filled rows"""
    g = [["."] * w for _ in range(h)]
    for x0, sweep, tall, tip in rays:
        for q in range(tall * 3 + 1):
            k = q / (tall * 3)
            x, y = x0 + sweep * k ** 1.8, h - 1 - tall * k
            r = 1 if k < 0.35 else 0
            for d in range(-r if k < 0.2 else 0, r + 1):
                if 0 <= round(x) + d < w and 0 <= round(y) < h:
                    g[round(y)][round(x) + d] = "#"
        x, y = round(x0 + sweep), h - 1 - tall
        for a in range(tip + 1):
            for b in range(tip):
                if 0 <= x + a < w and 0 <= y + b < h:
                    g[y + b][x + a] = "#"
    for j in range(base):
        for i in range(min(r[0] for r in rays), min(w, max(r[0] for r in rays) + 2)):
            g[h - 1 - j][i] = "#"
    return ["".join(r) for r in g]


OAR = rows("""
##..............##..
.####.........######
....#####..#########
.......###########..
............####....
""")


def oarfish_boxes():
    q = Build(RIBBON, 1.75, -10.9, rise=0.1, reach=0.24)
    q.fins("F", lambda g: (4.6 if g % 2 == 0 else 2.4) * (1.15 - g / 69 * 0.45), thick=0.36)
    q.tail(rows("""
#####.....
########..
##########
########..
#####.....
"""), 0.45)
    y, z = q.y, q.zf
    q.add(Box("Head", (0, y, z), (0, y + 0.15, z - 1.15), (1.95, 3.67, 2.9), "Neck"),
          Box("Snout", (0, y, z - 2.3), (0, y - 0.35, z - 2.8), (1.6, 2.0, 1.0), "Head"),
          Box("Jaw", (0, y - 1.2, z - 0.8), (0, y - 1.5, z - 2.0), (1.45, 1.0, 2.9), "Head"),
          Box("CrestA", (0, y + 1.8, z - 1.5), (0, y + 1.6 + 3.0, z + 0.55), parent="Head", mask=plume(15, 18, [(0, 9, 17, 3), (2, 10, 13, 2), (4, 9, 9, 2)], 2), thick=0.45),
          Box("CrestB", (0, y + 1.8, z - 0.2), (0, y + 1.7 + 1.67, z + 1.5), parent="Neck", mask=plume(12, 10, [(0, 8, 9, 2), (3, 7, 6, 2)], 2), thick=0.4))
    q.add(pair("Oar", (0.55, y - 1.6, z - 0.4), (0.8, y - 2.3, z + 2.6), mask=OAR, thick=0.36, parent="Neck"))
    return q


def static_boxes():
    # the picture has slipped: every other slice of the ribbon is torn sideways
    jog = {"Neck": (0.0, 0.0), "Body": (0.32, 0.28), "S1": (-0.32, -0.2), "S2": (0.30, 0.3), "S3": (-0.28, -0.18), "S4": (0.26, 0.26), "S5": (-0.2, -0.12), "S6": (0.12, 0.16)}
    segs = [(n, px, w + 0.35, h) for n, px, w, h in RIBBON]
    q = Build(segs, 1.75, -10.9, rise=0.1, reach=0.16, jog=jog)
    q.fins("F", lambda g: [4, 4, 1, 1, 3, 3, 3, 1, 5, 5, 2][int(g) % 11] * (1.05 - g / 69 * 0.4), thick=0.5)
    q.tail(rows("""
###..###..
##########
..###..###
##########
#####..##.
..#######.
"""), 0.6)
    y, z = q.y, q.zf
    ears = [["."] * 17 for _ in range(15)]
    for k in range(15):  # rabbit ears
        for x in (8 - k * 7 / 14, 8 + k * 7 / 14):
            ears[14 - k][round(x)] = "#"
            if k < 13:
                ears[14 - k][min(16, round(x) + (1 if x < 8 else -1))] = "#"
    for x in (0, 14):
        for a in range(3):
            for b in range(3):
                ears[b][x + a] = "#"
    q.add(Box("Head", (0, y, z), (0, y + 0.25, z - 1.35), (3.67, 3.67, 3.33), "Neck"),  # an old television
          Box("Screen", (0, y + 0.3, z - 2.9), (0, y + 0.42, z - 3.0), (3.0, 2.67, 0.67), "Head"),
          Box("Jaw", (0, y - 1.3, z - 0.6), (0, y - 1.75, z - 1.95), (3.33, 1.0, 3.33), "Head"),
          Box("CrestA", (0, y + 1.9, z - 1.4), (0, y + 1.9 + 2.4, z - 1.4), parent="Head", mask=["".join(r) for r in ears], plane="front", thick=0.4),
          Box("CrestB", (0, y + 1.9, z - 0.2), (0, y + 2.2, z - 0.35), (1.67, 0.67, 1.0), "Head"))
    q.add(pair("Oar", (0.65, y - 1.6, z + 0.2), (0.95, y - 2.3, z + 2.9), mask=rows("""
##............####
####.........#####
..####...######...
....#########.....
.......###...#####
.............####.
"""), thick=0.4, parent="Neck"))
    return q


def paint_oarfish(c, box, P):
    half(P, box)
    top, back, belly, red = P["top"], P["back"], P["belly"], P["red"]
    off = P["off"].get(box, 0)
    if box in SPINE:
        c.fill(top)
        if c.side:
            for j in range(c.h):  # long bands of silver
                c.row(j, (mix(top, P["blue"], 0.45), top, belly, top, mix(top, back, 0.35))[min(4, j * 5 // c.h)])
            for i in range(c.w):
                a = off + i
                if a % 9 in (3, 4):  # slanting ink dashes
                    for j in range(2, c.h - 3):
                        if (j + a % 9) % 4 < 2:
                            c.put(i, j, P["ink"])
                if a % 5 == 0:
                    c.put(i, c.h // 2, (255, 255, 255), True)
        elif c.face == "top":
            c.fill(mix(top, P["blue"], 0.6))
    elif box in ("CrestA", "CrestB") or box[0] == "F" and box[1:].isdigit():
        c.fill(red)
        for j in range(c.h):
            for i in range(c.w):
                if j < 3 and box[0] == "C":
                    c.put(i, j, P["tip"])
                elif box[0] == "F" and j == c.h - 1:
                    c.put(i, j, mul(red, 0.72))
                elif box[0] == "F" and (off + i) % 2 == 0 and j == 0:
                    c.put(i, j, P["tip"])
    elif box.startswith("Oar"):
        c.fill(red)
        c.rect(12, 0, 8, c.h, P["tip"])
        c.rect(14, 1, 4, 1, red)
    elif box == "Tail":
        c.fill(red)
        c.rect(0, 1, 4, 3, top)
    elif box == "Head":
        c.countershade(P["blue"], top, 0.42, False)
        if c.side:
            c.rect(-2, 4, 1, 5, back)  # gill cover
            c.put(-3, 3, back)
            c.put(-3, 9, back)
            c.rect(2, 7, 4, 1, mix(top, back, 0.5))
        elif c.face == "front":
            c.fill(P["blue"])
    elif box == "Snout":
        c.fill(top)
        c.row(0, P["blue"])
        if c.face == "front":
            c.rect(1, 1, 1, 1, P["ink"])
            c.rect(-2, 1, 1, 1, P["ink"])
        if c.face == "bottom":
            c.fill(P["mouth"])
        elif c.face != "top":
            c.row(-1, P["lip"])
    elif box == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
        elif c.face != "bottom":
            c.row(0, P["lip"])
    else:
        c.fill(top)


BARS = ((240, 240, 240), (250, 230, 60), (60, 226, 240), (70, 220, 90), (236, 70, 220), (236, 60, 60), (60, 80, 230))


def paint_static(c, box, P):
    half(P, box)
    r = c.rnd
    grey = ((28, 28, 34), (92, 92, 100), (168, 168, 176), (244, 244, 248))

    def snow(calm=0.0):
        """television snow in short dashes, so it reads as a screen and not as dirt"""
        for j in range(c.h):
            i = 0
            while i < c.w:
                n = 1 + r.randrange(3)
                col = r.choice(grey) if r.random() > calm else grey[2]
                for q in range(n):
                    if i + q < c.w:
                        c.put(i + q, j, col, True)
                i += n

    if box in SPINE:
        snow(0.35)
        if c.side:
            c.row(0, grey[0])
            c.row(-1, grey[0])
            j = 2 + (P["off"].get(box, 0) * 3) % max(1, c.h - 4)  # one torn line of colour bars per slice
            for i in range(c.w):
                c.put(i, j, BARS[(i // 2) % 7], True)
                c.put(i, j + 1, BARS[(i // 2) % 7], True)
        elif c.face in ("front", "back"):
            for i in range(c.w):
                for j in range(c.h):
                    c.put(i, j, BARS[i * 7 // c.w], True)
        elif c.face == "top":
            c.stripes(grey[0], 4, 2, vertical=False)
    elif box[0] == "F" and box[1:].isdigit() or box == "Tail" or box.startswith("Oar"):
        for j in range(c.h):
            for i in range(c.w):
                a = P["off"].get(box, 0) + i
                c.put(i, j, grey[3] if j == 0 or a % 11 in (4, 8) else grey[2] if j % 2 else grey[1])
        if box.startswith("Oar"):
            c.fill(grey[0])
            for q, i in enumerate(range(c.w - 5, c.w)):
                for j in range(c.h):
                    c.put(i, j, BARS[1 + q], True)
    elif box == "Head":
        c.fill(P["case"])
        if c.side:
            c.border(mul(P["case"], 0.7))
            for j in range(3, 9, 2):  # speaker slots
                c.rect(-4, j, 3, 1, grey[0])
        elif c.face == "front":
            c.border(mul(P["case"], 0.75))
        elif c.face == "bottom":
            c.fill(P["mouth"])
        elif c.face == "top":
            c.stripes(mul(P["case"], 0.75), 3, 1, start=2, vertical=False)
    elif box == "Screen":
        c.fill((34, 34, 44))
        for j in range(1, c.h, 2):
            for i in range(c.w):
                if r.random() < 0.4:
                    c.put(i, j, (64, 64, 78), True)
        if c.face == "front":
            c.border(grey[0])
            for i in range(1, c.w - 1):
                c.put(i, -2, BARS[(i - 1) * 7 // (c.w - 2)], True)
    elif box == "Jaw":
        c.fill(P["case"])
        if c.face == "top":
            c.fill(P["mouth"])
            c.stripes(grey[1], 3, 1, vertical=False)
        elif c.face != "bottom":
            for i in range(c.w):
                c.put(i, 0, grey[3] if i % 2 else grey[0], True)
            if c.face == "front":  # dials
                c.rect(2, 1, 1, 1, BARS[5], True)
                c.rect(4, 1, 1, 1, BARS[1], True)
                c.rect(-3, 1, 1, 1, BARS[3], True)
    elif box == "CrestA":
        c.fill(grey[2])
        for i in range(c.w):
            for j in range(3):
                c.put(i, j, BARS[5] if i < c.w // 2 else BARS[2], True)
    elif box == "CrestB":
        c.fill(grey[0])
    else:
        c.fill(grey[2])


OR = Rig(["Head", "Neck", "Body", "S1", "S2", "S3", "S4", "S5", "S6", "Tail"], ("Jaw",))


def crest(t, lift=0.0, sway=0.10, turns=1):
    return dict(CrestA=(lift + 0.7 * sway * s(turns * t, -0.5), 0, sway * s(turns * t, -0.9)), CrestB=(lift * 0.8 + 0.9 * sway * s(turns * t, -1.2), 0, 1.3 * sway * s(turns * t, -1.6)))


def rowing(t, amp, base=0.0, turns=1, out=0.12):
    """the two long oars, one stroke after the other"""
    return dict(OarL=(base + amp * s(turns * t), 0, -out - 0.3 * amp * s(turns * t, 1.0)), OarR=(base + amp * s(turns * t, math.pi), 0, out + 0.3 * amp * s(turns * t, 1.0 + math.pi)))


def oar_swim(t, a=1.0):
    """the real one keeps its body long and lets the red fringe do the work"""
    return plus(st(wave(10, t, 0.07 * a, 0.50 * a, TAU * 0.95, 0.4), wave(10, t, 0.05, 0.13 * a, TAU * 0.8, 2.0), wave(10, t, 0.05, 0.20 * a, 3.4, -0.6), (0, 1.30 + 0.18 * s(t, 0.8), 0)),
                st(Jaw=(-0.10 - 0.06 * s(t, 0.6), 0, 0), **crest(t, 0.0, 0.12), **rowing(t, 0.24, -0.06), **ripple(t, "F", 8, 0.46 * a, 1.15, turns=2)))


def oar_chase(t):
    snap = max(0.0, s(2 * t, 0.3)) ** 0.6
    return plus(st(wave(10, t, 0.16, 0.92, TAU * 1.15, 0.4), [0.16 + 0.10 * s(2 * t)] + [0.10 * s(t, 1.5 - 0.6 * i) for i in range(1, 10)], wave(10, t, 0.20, 0.30, 3.4, -0.6), (0, 1.35 + 0.30 * s(2 * t), 0.5 * s(2 * t, 1.2))),
                st(Jaw=(-0.20 - 0.60 * snap, 0, 0), **crest(t, 0.50, 0.14, 2), **rowing(t, 0.26, -0.08, 2, 0.10), **ripple(t, "F", 8, 0.62, 1.2, turns=2, lean=0.0)))


def oar_idle(t):
    """hangs head-up in the water like the real one, swaying like a flag"""
    return plus(st([0.0, -0.15, -0.4, -0.6, -0.35, 0.3, 0.9, 1.1, 0.9, 0.4], [0.06, 0.62, 0.80, 0.66, 0.36, 0.10, 0, 0, 0, 0], 0, (0, 0.30 + 0.16 * s(t, 0.4), 0), 1.0),
                st(wave(10, t, 0.14, 0.24, 3.6), [0.05 * s(t, 1.2), 0.05 * s(t, 0.8), 0.05 * s(t, 0.4), 0.04 * s(t), 0, 0, 0, 0, 0, 0], wave(10, t, 0.05, 0.08, 3.0)),
                st(Jaw=(-0.14 - 0.08 * s(t, 1.0), 0, 0), **crest(t, -0.04, 0.12), **rowing(t, 0.28, 0.45), **ripple(t, "F", 8, 0.30, 1.1, turns=2)))


OAR_COIL = [0.4, 0.1, -0.3, -0.8, -1.4, -2.05, -2.75, -3.45, -4.15, -4.8]


def oar_sleep(t):
    b = s(t)
    lay = {f"F{i}": (0, 0, (0.5 + 0.06 * i) + 0.05 * s(t, -0.5 * i)) for i in range(8)}
    return st(OAR_COIL, [-0.12 + 0.025 * b, 0.10, 0.08, 0.02, 0, 0, 0, 0, 0, 0], [0.10, 0.06, 0.05, 0.05, 0.05, 0.05, 0.05, 0.05, 0.05, 0.05], (0, 0.03 + 0.04 * b, 4.2), 1.0,
              Jaw=(-0.05 - 0.05 * b, 0, 0), CrestA=(0.62 + 0.03 * b, 0, 0.12), CrestB=(0.45 + 0.03 * s(t, -0.6), 0, 0.16), OarL=(-0.40, -0.12, -0.45), OarR=(-0.36, 0.12, 0.45), **lay)


def oar_wake(t):
    jolt = st([0.3, -0.1, -0.5, -1.0, -1.5, -2.0, -2.6, -3.1, -3.5, -3.8], [0.35, 0.35, 0.15, 0, -0.1, -0.1, 0, 0.1, 0.2, 0.2], 0, (0, 1.8, 3.6), 1.0, Jaw=(-0.5, 0, 0), CrestA=(-0.30, 0, 0), CrestB=(-0.35, 0, 0), OarL=(0.1, 0, -0.9), OarR=(0.1, 0, 0.9))
    # stands up like a sea serpent, plume high
    roar = st([0.0, 0.0, -0.05, -0.2, -0.6, -0.9, -0.4, 0.5, 1.1, 1.3], [0.10, 0.95, 1.20, 1.10, 0.62, 0.15, 0, 0, 0, 0], 0, (0, 0.2, -0.5), 1.0, Jaw=(-0.85, 0, 0), CrestA=(-0.45, 0, 0), CrestB=(-0.45, 0, 0), OarL=(1.75, 0.35, -0.2), OarR=(1.75, -0.35, 0.2))
    shake = st([0.20, 0.07, 0, 0.04, -0.05, 0.05, -0.08, 0.1, -0.15, 0.3], 0, [0.10, 0.04], CrestA=(0.06, 0, 0.22), CrestB=(0.06, 0, -0.26), Jaw=(0.07, 0, 0), OarL=(0.12, 0, 0.12), OarR=(-0.12, 0, 0.12), **{f"F{i}": (0, 0, 0.45 * (1 if i % 2 else -1)) for i in range(8)})
    return coil_roar(OR, t, oar_sleep, oar_idle, jolt, roar, shake)


def oar_attack(t):
    """rears like a cobra and comes down like a whip"""
    rest = oar_swim(0, 0.6)
    cock = st([0.0, 0.1, 0.25, 0.1, -0.35, -0.6, -0.3, 0.3, 0.7, 0.8], [0.05, 0.85, 1.10, 0.80, 0.30, 0, 0, 0, 0, 0], 0, (0, 0.5, 1.6), 1.0, Jaw=(-0.95, 0, 0), CrestA=(-0.45, 0, 0), CrestB=(-0.45, 0, 0), OarL=(1.75, 0.35, -0.2), OarR=(1.75, -0.35, 0.2))
    lunge = st([0, 0, 0, 0.05, 0, -0.1, -0.05, 0.1, 0.15, -0.1], [0.12, 0.10, 0.06, 0, -0.05, 0, 0, 0, 0, 0], 0, (0, 0.8, -2.0), 0.3, Jaw=(-1.0, 0, 0), CrestA=(0.75, 0, 0), CrestB=(0.6, 0, 0), OarL=(-0.15, 0, -0.1), OarR=(-0.15, 0, 0.1))
    bite = st([0, 0, 0, 0.05, 0.05, 0, -0.1, -0.1, 0.1, 0.4], [-0.22, -0.16, -0.08, 0, 0.05, 0.05, 0, 0, 0, 0], 0, (0, 0.3, -2.8), 0.2, Jaw=(0.04, 0, 0), CrestA=(-0.30, 0, 0), CrestB=(-0.25, 0, 0), OarL=(-0.1, 0, -0.35), OarR=(-0.1, 0, 0.35))
    shake = st([0.42, 0.25, 0.04, -0.12, -0.2, 0, 0.2, 0.3, 0.1, -0.5], 0, [0.28, 0.14], CrestA=(0, 0, -0.30), CrestB=(0, 0, -0.35))
    return strike(OR, t, rest, cock, lunge, bite, shake, turns=5.5)


OAR_CLIPS = cs("OarfishClips", OR, oar_swim, oar_chase, oar_idle, oar_sleep, oar_attack, oar_wake, (2.2, 0.8, 3.6, 4.6))


# ================================================================ the creatures
def mob(species, template, q, palette, paint, clips, rig, studs, eyes, first=False):
    P = dict(palette)
    P["off"], P["dims"] = q.off, {b.name: b.size for b in q.boxes}
    P["masks"] = {b.name: b.mask for b in q.boxes if b.mask}
    P.setdefault("lid", P.get("back", P.get("top")))
    m = Mob(species, template, q.boxes, P, paint, clips, studs, eyes)
    if first:
        rig.use(m)
    return m


WHITE = (255, 255, 250)
WOLF = dict(top=(126, 132, 144), back=(92, 98, 112), belly=(206, 204, 200), spot=(50, 54, 68), ring=(166, 172, 182), hair=(232, 232, 226),
            lip=(196, 150, 140), mouth=(120, 30, 44), tongue=(226, 110, 120), tooth=(250, 240, 205), lid=(104, 110, 122))
TAFFY = dict(top=(255, 168, 70), orange=(255, 168, 70), pink=(255, 92, 156), cream=(255, 244, 214), mint=(110, 226, 206), cherry=(226, 30, 62),
             mouth=(150, 24, 84), tooth=(255, 255, 250), lid=(255, 92, 156))

MORAY = dict(top=(116, 158, 66), back=(54, 88, 40), belly=(214, 224, 140), pale=(228, 226, 116), gill=(36, 60, 30), mouth=(150, 30, 66), gum=(238, 120, 138), tooth=WHITE, tube=(255, 196, 60), lid=(82, 120, 50))
COMET = dict(top=(196, 240, 255), ice=(206, 244, 255), sky=(112, 206, 255), blue=(52, 104, 232), night=(34, 34, 128), star=(255, 250, 190), mouth=(28, 40, 130), lid=(150, 214, 250))
ELECTRIC = dict(top=(54, 60, 84), back=(34, 38, 56), belly=(255, 164, 48), volt=(255, 232, 40), fin=(240, 130, 40), pit=(130, 250, 255), mouth=(140, 30, 50), gum=(240, 110, 110), tooth=WHITE, lid=(40, 46, 66))
GULPER = dict(kind="gulper", top=(48, 48, 66), back=(28, 28, 42), belly=(76, 72, 96), inside=(236, 72, 84), pleat=(186, 36, 58), gullet=(70, 8, 26), pouch=(62, 56, 78), fold=(42, 38, 56), lip=(120, 104, 134), dot=(255, 150, 176),
              accent=(255, 96, 130), tooth=WHITE, lid=(34, 34, 50))
PELICAN = dict(kind="pelican", top=(70, 50, 46), back=(44, 30, 30), belly=(120, 80, 58), inside=(255, 190, 110), pleat=(232, 130, 52), gullet=(110, 30, 14), pouch=(255, 156, 58), fold=(222, 112, 34), lip=(255, 206, 120), dot=(255, 200, 90),
               accent=(255, 150, 60), tooth=WHITE, lid=(54, 38, 36))
DARK = dict(kind="dark", top=(34, 20, 56), back=(16, 8, 30), belly=(58, 32, 96), inside=(82, 26, 140), pleat=(48, 12, 90), gullet=(8, 2, 16), pouch=(40, 22, 70), fold=(22, 10, 42), lip=(150, 80, 232), dot=(222, 160, 255),
            accent=(150, 70, 240), star=(236, 214, 255), tooth=(232, 206, 255), lid=(24, 12, 42))
OARF = dict(top=(206, 218, 234), back=(120, 134, 158), belly=(244, 248, 255), blue=(84, 120, 176), ink=(70, 88, 122), red=(228, 42, 54), tip=(255, 128, 110), mouth=(150, 30, 50), lip=(232, 150, 150), lid=(84, 120, 176))
STATIC = dict(top=(168, 168, 176), case=(74, 70, 82), mouth=(20, 20, 26), lid=(46, 44, 54))

MOBS = [
    mob("Wolf Eel", "WolfEel", wolf_boxes(), WOLF, paint_wolf, WOLF_CLIPS, WR, 26,
        [Eye("Head", 1, 5, 3, 3, white=(255, 214, 92), pupil=(24, 20, 22), ring=(60, 62, 74))], True),
    mob("Taffy Eel", "TaffyEel", taffy_boxes(), TAFFY, paint_taffy, WOLF_CLIPS, WR, 25.5,
        [Eye("Head", 1, 4, 4, 4, white=(255, 255, 255), pupil=(96, 20, 70), ring=(255, 92, 156))]),
    mob("Comet Eel", "CometEel", comet_boxes(), COMET, paint_comet, MORAY_CLIPS, MR, 21,
        [Eye("Head", 1, 2, 3, 3, white=(255, 255, 255), pupil=(24, 40, 150), ring=(40, 84, 214))], True),
    mob("Moray Eel", "MorayEel", moray_boxes(), MORAY, paint_moray, MORAY_CLIPS, MR, 21,
        [Eye("Head", 1, 2, 3, 3, white=(255, 250, 220), pupil=(20, 20, 24), ring=(40, 66, 32), pupil_at=(1, 1))]),
    mob("Electric Eel", "ElectricEel", electric_boxes(), ELECTRIC, paint_electric, ELECTRIC_CLIPS, ER, 27.5,
        [Eye("Head", 1, 3, 4, 3, white=(170, 255, 255), pupil=(14, 20, 40), ring=(255, 214, 40))], True),
    mob("Gulper Eel", "GulperEel", gulper_boxes(), GULPER, paint_gulper, GULPER_CLIPS, GR, 21.5,
        [Eye("EyeBar", 1, 1, 5, 3, white=(255, 255, 255), pupil=(20, 14, 30), ring=(255, 96, 130), pupil_at=(1, 1))], True),
    mob("Pelican Eel", "PelicanEel", pelican_boxes(), PELICAN, paint_gulper, GULPER_CLIPS, GR, 21.8,
        [Eye("Cranium", 2, 1, 4, 4, white=(255, 244, 214), pupil=(40, 16, 12), ring=(255, 150, 60))]),
    mob("Dark Matter Eel", "DarkMatterEel", dark_boxes(), DARK, paint_gulper, GULPER_CLIPS, GR, 24,
        [Eye("Cranium", 1, 1, 4, 3, white=(255, 120, 255), pupil=(26, 0, 44), ring=(12, 4, 24), pupil_at=(1, 1))]),
    mob("Oarfish", "Oarfish", oarfish_boxes(), OARF, paint_oarfish, OAR_CLIPS, OR, 29.5,
        [Eye("Head", 1, 2, 4, 4, white=(255, 240, 180), pupil=(18, 22, 40), ring=(52, 78, 126))], True),
    mob("Static Oarfish", "StaticOarfish", static_boxes(), STATIC, paint_static, OAR_CLIPS, OR, 29.5,
        [Eye("Head", 1, 3, 4, 4, white=(250, 250, 255), pupil=(16, 16, 22), ring=(24, 22, 30)),
         Eye("Screen", 1, 1, 3, 4, face="front", white=(255, 255, 255), pupil=(10, 10, 16), shine=None, pupil_at=(1, 1))]),
]

if __name__ == "__main__":
    run("Eels", MOBS, "mobs_eels.py")
