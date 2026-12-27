# "The Lost Sea", family LostTide (see boxlib.py): the guardians of Fossil Lagoon and Frostbite Bay.
# Ten creatures, ten bodies, ten clip sets:
#   Fossil Lagoon   HelicoprionClips    Helicoprion       a buzz saw of teeth on two jaw arms, spins up to bite
#                   DunkleosteusClips   Dunkleosteus      a bone tank with guillotine blades
#                   AmmoniteClips       Giant Ammonite    an old sage in a great ribbed shell, beard of tentacles
#                   TrilobiteClips      Trilobite King    an armoured crawler whose crown slips when it sleeps
#                   PlesiosaurClips     Plesiosaur        a swan neck on four flying paddles
#   Frostbite Bay   WalrusClips         Walrus Warlord    fur, horned helm, moustache, and tusks like pickaxes
#                   FrostOrcaClips      Frost Orca        plated in ice shards, a glowing ice blade on its back
#                   LeopardSealClips    Leopard Seal      sways like a snake behind a far too wide grin
#                   YetiCrabClips       Yeti Crab         a blue ape face in white fur: beats its chest, pounds the floor
#                   IceNarwhalClips     Ice Narwhal       a knight with a glowing lance
# Everything is measured in PIXELS (3 a stud): x right, y up, z back, floor at y = 0.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxlib
from boxlib import *  # noqa: F401,F403
_plain_setup = boxlib.setup_render
from mobs_fish import solid, solids, cut, cuts, up, down, h2, cloud, painter, fin_skin, lr, pulse, ring, hump, shift, scutes, _own_side, _px
from mobs_deep import separate, chomp

boxlib.setup_render = _plain_setup  # the other families hang their own preview glass on it
IVORY = (255, 250, 232)
WHITE = (255, 255, 250)


# ================================================================ shapes drawn as outlines
def _raster(plane, rings, at):
    """outline(s) in creature pixels -> (mask, middle). side = (z, y), top = (x, z), front = (x, y)"""
    us, vs = [p[0] for r in rings for p in r], [p[1] for r in rings for p in r]
    u0, v0, v1 = min(us), min(vs), max(vs)
    W, H = math.ceil(max(us) - u0 - 1e-6), math.ceil(v1 - v0 - 1e-6)

    def inside(u, v):
        for pts in rings:
            odd = False
            for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
                if (y1 > v) != (y2 > v) and u < (x2 - x1) * (v - y1) / (y2 - y1) + x1:
                    odd = not odd
            if odd:
                return True
        return False
    on = [[inside(u0 + i + 0.5, v0 + j + 0.5 if plane == "top" else v1 - j - 0.5) for i in range(W)] for j in range(H)]
    js = [j for j in range(H) if any(on[j])]
    iz = [i for i in range(W) if any(r[i] for r in on)]
    i0, i1, j0, j1 = iz[0], iz[-1] + 1, js[0], js[-1] + 1
    mask = ["".join("#" if q else "." for q in r[i0:i1]) for r in on[j0:j1]]
    u, v = u0 + (i0 + i1) / 2, (v0 + (j0 + j1) / 2 if plane == "top" else v1 - (j0 + j1) / 2)
    return mask, {"side": (at, v, u), "top": (u, at, v), "front": (u, v, at)}[plane]


def shape(name, parent, joint, plane, at, thick, *rings, **kw):
    """a cut-out from its outline(s); at = where it sits along its thin axis"""
    mask, mid = _raster(plane, rings, at)
    return Box(name, _px(joint), _px(mid), parent=parent, mask=mask, plane=plane, thick=thick / PX, **kw)


def shapes(name, parent, joint, plane, at, thick, *rings, **kw):
    """the same, as a left/right pair (give the +X one)"""
    mask, mid = _raster(plane, rings, at)
    return _own_side(pair(name, _px(joint), _px(mid), mask=mask, plane=plane, thick=thick / PX, parent=parent, **kw))


# ================================================================ skins
def along_of(c, x, z):
    return z if c.side or c.face in ("top", "bottom") else x


def hide(c, P, seam, seed=1, wob=1.3, spine=3.0):
    """dark back, main colour, pale belly; the seam wanders and runs on from box to box"""
    def f(x, y, z):
        if c.face == "top":
            return P["back"] if abs(x) < spine + 2 * cloud(z, 0, seed) else P["top"]
        if c.face == "bottom":
            return P["belly"]
        e = seam + wob * 2 * (cloud(along_of(c, x, z), 3, seed, 3.2) - 0.5)
        return P["top"] if y > e + 0.8 else mix(P["top"], P["belly"], 0.45) if y > e - 0.4 else P["belly"]
    c.each(f)


def allbright(c, col):
    c.fill(col)
    c.bright = {(i, j) for i in range(c.w) for j in range(c.h)}


def tooth_skin(c, tooth, root, up_=True, rows=2):
    """ivory teeth, stained at the gum"""
    allbright(c, tooth)
    for k in range(rows):
        for i in range(c.w):
            c.put(i, -1 - k if up_ else k, mix(root, tooth, k / rows), True)


ICE = ((236, 252, 255), (178, 236, 255), (118, 208, 250), (76, 164, 232))


def ice_skin(c, cols=ICE, slope=0.6, seed=0):
    """cut ice: flat facets split by slanting edges, white along the lit rim"""
    for j in range(c.h):
        for i in range(c.w):
            if not c.on(i, j):
                continue
            k = int((i + slope * j) // 3 + 7 * h2("ice", seed)) % 4
            col = cols[(1, 2, 1, 3)[k]]
            if not c.on(i, j - 1) or not c.on(i - 1, j):
                col = cols[0]
            elif not c.on(i + 1, j) or not c.on(i, j + 1):
                col = cols[3]
            c.put(i, j, col, True)


def fur_skin(c, white, shade, deep, seed=0, length=6):
    """combed fur: rows of pointed locks, each with a shadow under its tip"""
    for i in range(c.w):
        for j in range(c.h):
            if not c.on(i, j):
                continue
            row = (j + length) // length
            u = (i + (2 if row % 2 else 0) + int(3 * h2("lock", seed, row))) % 5
            tip = length - 1 - abs(u - 2) - int(2 * h2("lag", seed, row, (i + (2 if row % 2 else 0) + int(3 * h2("lock", seed, row))) // 5))
            k = j % length
            col = shade if k == tip else deep if k == tip + 1 and u == 2 else white
            if not c.on(i, j + 1) and c.h > 3:
                col = shade
            c.put(i, j, col)


def rimmed(c, col, inner=None):
    """a one-pixel rim along the cut-out edge"""
    hit = [(i, j) for j in range(c.h) for i in range(c.w) if c.on(i, j) and not (c.on(i - 1, j) and c.on(i + 1, j) and c.on(i, j - 1) and c.on(i, j + 1))]
    for i, j in hit:
        c.put(i, j, col)
    if inner:
        for i, j in hit:
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if c.on(i + a, j + b) and (i + a, j + b) not in hit:
                    c.put(i + a, j + b, inner)


def seam_line(c, pts, col, bright=False):
    """a polyline in pixels of this face"""
    for (i0, j0), (i1, j1) in zip(pts, pts[1:]):
        n = max(abs(i1 - i0), abs(j1 - j0), 1)
        for k in range(n + 1):
            i, j = round(i0 + (i1 - i0) * k / n), round(j0 + (j1 - j0) * k / n)
            if 0 <= i < c.w and 0 <= j < c.h:
                c.put(i, j, col, bright)


# ================================================================ motion
def rotm(yaw, pitch, roll=0.0):
    return Matrix.Rotation(yaw, 3, "Y") @ Matrix.Rotation(pitch, 3, "X") @ Matrix.Rotation(roll, 3, "Z")


def aim(names, dirs):
    """a chain of boxes, given the way each one points: (yaw, pitch[, roll]) seen from the root box"""
    out, prev = {}, Matrix.Identity(3)
    for n, d in zip(names, dirs):
        R = rotm(*d)
        e = (prev.transposed() @ R).to_euler("ZYX")
        out[n] = (e.x, e.y, e.z)
        prev = R
    return out


def shiver(t, a, b, turns):
    """a shake that swells and dies away between a and b"""
    return hump(t, a, b) * math.sin((t - a) * TAU * turns)


def settle(t, t0, turns, fade):
    return ring(t, t0, turns, fade)


def both(p):
    """poses written for the +X side ("LegR") -> both sides, mirrored"""
    out = dict(p)
    for k, v in p.items():
        if k.endswith("R") and k[:-1] + "L" not in p:
            out[k[:-1] + "L"] = (v[0], -v[1], -v[2])
    return out


def clipset(name, fns, secs=(1.8, 0.7, 3.4, 4.2), optional=()):
    swim, chase, idle, sleep, attack, wake = fns
    return ClipSet(name, [("Swim", "cycle", secs[0], swim), ("Chase", "cycle", secs[1], chase), ("Idle", "cycle", secs[2], idle),
                          ("Sleep", "cycle", secs[3], sleep), ("Attack", "once", 1.0, attack), ("Wake", "once", 1.4, wake)], {"Attack": 0.5}, optional)


# ================================================================ 1. HELICOPRION
SAW_N, SAW_R, SAW_H, SAW_T = 29, 10.2, 4.2, 12
SAW_AT = (0, 12, -34)


def saw_mask():
    rows = []
    for j in range(SAW_N):
        r = ""
        for i in range(SAW_N):
            x, y = i + 0.5 - SAW_N / 2, j + 0.5 - SAW_N / 2
            a = (math.atan2(y, x) / TAU * SAW_T) % 1
            r += "#" if math.hypot(x, y) < SAW_R + SAW_H * (1 - a) ** 0.8 else "."
        rows.append(r)
    return rows


def helicoprion():
    b = [
        solid("Body", None, (0, 22, 0), 14, (14, 30), (-10, 9)),
        solid("Hump", "Body", (0, 30, 0), 9, (29.6, 32), (-8, 7)),
        solid("Head", "Body", (0, 22, -9), 13, (16, 29), (-23, -9)),
        solid("Snout", "Head", (0, 24, -22), 10, (20.5, 27.6), (-35.4, -22.5)),
        solid("Nose", "Snout", (0, 24, -34), 7.4, (21.5, 26.8), (-39, -35)),
        solid("Jaw", "Head", (0, 16.5, -10), 11, (9, 16.4), (-22, -8.5)),
        cut("Whorl", "Jaw", SAW_AT, saw_mask(), 0, SAW_AT[1] - SAW_N / 2, SAW_AT[2] - SAW_N / 2, thick=3),
        solid("Hub", "Whorl", SAW_AT, 4.6, (SAW_AT[1] - 2, SAW_AT[1] + 2), (SAW_AT[2] - 2, SAW_AT[2] + 2), glow=(255, 140, 20), light=14),
        solid("Mid", "Body", (0, 22, 8), 11, (16, 28), (8, 20)),
        solid("TailBase", "Mid", (0, 22, 19), 6, (18.5, 25.5), (19, 30)),
        shape("Tail", "TailBase", (0, 22, 29), "side", 0, 2, [(28, 25), (33, 28), (41, 41), (45, 42), (40, 25), (39, 20), (43, 6), (38, 7), (32, 15), (28, 19)]),
        shape("Dorsal", "Body", (0, 31, -5), "side", 0, 2.4, [(-8, 29), (-1, 44), (6, 53), (9, 53), (6, 42), (7, 33), (9, 29)]),
        shape("Dorsal2", "Mid", (0, 28, 10), "side", 0, 1.6, [(9, 26), (15, 35), (18, 35), (16, 29), (18, 26)]),
    ]
    # the two halves of the lower jaw hold the saw like a cradle
    b += shapes("JawArm", "Jaw", (3.4, 11, -20), "side", 3.7, 3, [(-19, 16.6), (-23, 15.4), (-27, 11), (-32, 7), (-37, 4.6), (-42, 5.6), (-42.6, 3), (-37, -0.4), (-29, 0.6), (-23, 5), (-19, 9)])
    b += shapes("Brow", "Head", (6.6, 26, -10), "side", 7.2, 2.6, [(-23, 23.6), (-23, 26.6), (-14, 30.4), (-9, 30.4), (-9, 28), (-15, 27.4)])
    b += shapes("Pec", "Body", (6.5, 16, -4), "top", 16, 1.8, [(6, -7), (14, -5), (17, -2.5), (17, 5.5), (12, 5), (6, 3)])
    b += shapes("PecTip", "Pec*", (17, 16, 1), "top", 16, 1.4, [(16, -2.8), (24, 3), (29, 10), (28, 11), (22, 8.6), (16, 5.4)])
    b += shapes("Pelvic", "Mid", (4.5, 17, 12), "top", 17, 1.4, [(4, 10), (9, 12), (12, 17), (8, 17), (4, 15)])
    return b


def helicoprion_skin(c, name, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if name == "Whorl":
        m = SAW_N / 2
        for j in range(c.h):
            for i in range(c.w):
                x, y = i + 0.5 - m, j + 0.5 - m
                r, a = math.hypot(x, y), math.atan2(y, x) / TAU
                if r > SAW_R - 0.6:
                    k = (a * SAW_T) % 1
                    c.put(i, j, P["steel"] if k > 0.72 else IVORY, True)
                elif r > SAW_R - 1.9:
                    c.put(i, j, P["groove"])
                else:  # the older, smaller teeth curl in towards the middle
                    q = (r - 2.9 * a) % 2.9
                    c.put(i, j, P["groove"] if q < 1.05 else IVORY if (a * 15 + r) % 1 < 0.6 else P["steel"], q >= 1.05)
        return
    if name in ("Tail", "Dorsal", "Dorsal2"):
        fin_skin(c, name, top, mix(top, back, 0.55), back, root="f" if name == "Tail" else "d", every=3, rows=name == "Tail")
        for j in range(c.h):
            for i in range(c.w):
                x, y, z = c.at(i, j)
                if (name == "Dorsal" and y > 46) or (name == "Tail" and (y > 35 or y < 11)) or (name == "Dorsal2" and y > 32):
                    c.put(i, j, P["tip"])
        if name == "Dorsal":  # the long spine the fin hangs on
            for j in range(c.h):
                on = [i for i in range(c.w) if c.on(i, j)]
                if on:
                    c.put(on[0], j, IVORY, True)
                    c.put(on[0] + 1, j, P["steel"], True)
        return
    if name[:3] == "Pec" or name[:6] == "Pelvic":
        fin_skin(c, name, top if c.face == "top" else mix(belly, top, 0.35), mix(top, back, 0.6) if c.face == "top" else belly, back, root="s", every=3, rows=True)
        for j in range(c.h):
            for i in range(c.w):
                if abs(c.at(i, j)[0]) > 24:
                    c.put(i, j, P["tip"])
        return
    if name[:4] == "Brow":
        c.fill(back)
        c.row(0, mul(back, 1.25))
        return
    if name[:6] == "JawArm":
        c.fill(belly)
        for j in range(c.h):
            for i in range(c.w):
                if c.on(i, j) and not c.on(i, j - 2):
                    c.put(i, j, P["gum"])
                elif c.on(i, j) and not c.on(i, j + 1):
                    c.put(i, j, mul(belly, 0.82))
        return
    if name == "Hub":
        return
    hide(c, P, 20 if name not in ("Head", "Snout", "Nose") else 21.6, 4)

    def stripe(x, y, z):  # tiger bars that taper to a point on the flank
        if c.face in ("bottom", "front", "back") or y < 19:
            return None
        w = 2.5 * min(1.0, max(0.0, (y - 18.5) / 9)) if c.face != "top" else 2.4
        return P["stripe"] if abs((z + 0.35 * y + 1.4 * cloud(z, y, 9, 3) + (0.5 * abs(x) if c.face == "top" else 0)) % 7.4 - 3.7) < w / 2 else None
    if name in ("Body", "Mid", "TailBase", "Hump"):
        c.each(stripe)
    if name == "Body" and c.side:
        for g in range(5):
            for j in range(4, 12):
                c.put(1 + g * 2 + (1 if j > 7 else 0), j, P["gill"])
    if name == "Head":
        if c.side:
            c.rect(0, -2, c.w - 2, 1, P["gum"])
        elif c.face == "bottom":
            c.fill(P["mouth"])
    if name in ("Snout", "Nose"):
        if c.face == "bottom":
            c.fill(P["mouth"])
            if name == "Snout":
                c.rect(c.w // 2 - 2, 0, 4, c.h, mul(P["mouth"], 0.5))
        elif c.face != "top":
            c.row(-1, P["gum"])
            for i in range(0, c.w, 2):
                c.put(i, -1, IVORY, True)
        if name == "Nose" and c.side:
            c.put(1, 1, (40, 14, 16))
    if name == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
        elif c.face != "bottom":
            c.row(0, P["gum"])


HEL = dict(top=(206, 82, 44), back=(122, 34, 38), belly=(255, 226, 178), stripe=(96, 26, 36), tip=(255, 190, 92), gum=(196, 62, 74), mouth=(120, 18, 36),
           gill=(92, 18, 30), groove=(122, 70, 44), steel=(212, 190, 150), lid=(150, 50, 40))
HEL_TAIL = ["Mid", "TailBase", "Tail"]


def hel_fins(t, amp, base=0.0, sweep=0.0, n=1, ph=0.0):
    w = s(n * t, 0.3 + ph)
    return {"PecR": (0.10 * amp * s(n * t, 0.9 + ph), sweep, base + 0.20 * amp * w), "PecL": (0.10 * amp * s(n * t, 0.9 + ph), -sweep, -base - 0.20 * amp * w),
            "PecTipR": (0, 0, 0.10 + 0.26 * amp * s(n * t, -0.6 + ph)), "PecTipL": (0, 0, -0.10 - 0.26 * amp * s(n * t, -0.6 + ph)),
            "PelvicR": (0, 0, -0.1 + 0.12 * amp * s(n * t, -0.9)), "PelvicL": (0, 0, 0.1 - 0.12 * amp * s(n * t, -0.9))}


def hel_swim(t, amp=1.0, jaw=0.05):
    p = swish(t, HEL_TAIL, 0.46 * amp, lag=0.8, grow=0.85)
    p = add(p, hel_fins(t, amp), {
        "Head": (0.03 * amp * s(2 * t, 0.4), 0.11 * amp * s(t, 0.6), 0), "Jaw": (-jaw - 0.05 * s(t, 0.2), 0, 0),
        # the saw ticks over like an engine: it creeps back, then flicks on
        "Whorl": (0.42 * s(t) + 0.16 * s(2 * t, 0.7), 0, 0), "Dorsal": (0, 0, 0.07 * amp * s(t, -0.7)), "Dorsal2": (0, 0, 0.12 * amp * s(t, -1.2)),
    }, lr("Brow", x=0.04 * s(t, 1.4)))
    return p, (0.12 * amp * s(t, 2.2), 0.18 * amp * s(2 * t, 1.0), 0, 0.03 * amp * s(2 * t, 0.2), 0.10 * amp * s(t, 3.7), 0.07 * amp * s(t, 0.4))


def hel_chase(t):
    p, r = hel_swim(t, 1.45, 0.0)
    g = pulse(t, 2, 0.4, 1.5)
    p["Whorl"] = (1.35 * s(2 * t, -0.8), 0, 0)  # saws back and forth
    p = add(p, {"Head": (0.05 + 0.13 * g, 0, 0), "Jaw": (-0.14 - 0.40 * g, 0, 0)}, lr("Pec", y=0.45, z=-0.1), lr("Brow", x=-0.12))
    return p, shift(r, 0, 0.08 * g, -0.35 * g, 0.04 * g - 0.06, 0, 0.05 * s(t, 1.0))


def hel_idle(t):
    p, r = hel_swim(t, 0.4, 0.10)
    k = pulse(t, 1, -0.6, 5)  # now and then it revs the saw, just to hear it
    p = add(p, {"Head": (0.05 * s(t, 1.0) + 0.06 * k, 0.18 * s(t), 0), "Jaw": (-0.16 * k, 0, 0), "Whorl": (0.55 * k * s(6 * t), 0, 0)}, lr("Brow", x=-0.10 * k))
    return p, r


def hel_sleep(t):
    b, b2 = s(t), s(t, -0.9)
    p = {"Head": (0.17 + 0.02 * b, 0.06, 0), "Jaw": (0.24 - 0.04 * b, 0, 0), "Whorl": (0.10 * b2, 0, 0), "Mid": (0.04, 0.16, 0), "TailBase": (0.10, 0.26, 0),
         "Tail": (0.06, 0.32 + 0.05 * s(t, -1.4), 0), "Dorsal": (0, 0, 0.12), "Dorsal2": (0, 0, 0.2)}
    p = add(p, lr("Pec", y=0.10, z=-0.34 - 0.03 * b), lr("PecTip", z=-0.12 - 0.03 * b2), lr("Pelvic", z=-0.6), lr("Brow", x=0.10))
    return p, (0, -1.75 + 0.07 * b, 0, 0.03, 0, 0.06)


def hel_wake(t):
    a, z = hel_sleep(0), hel_idle(0)
    jolt = (add({"Head": (0.34, 0, 0), "Jaw": (-0.10, 0, 0), "Mid": (0, -0.24, 0), "TailBase": (0, -0.34, 0), "Tail": (0, -0.5, 0)},
                lr("Pec", z=0.65), lr("PecTip", z=0.4), lr("Brow", x=0.30)), (0, 1.0, 0.8, 0.26, 0, 0))
    dip = (add({"Head": (-0.10, 0, 0), "Jaw": (0.05, 0, 0)}, lr("Pec", z=-0.2), lr("Brow", x=-0.12)), (0, 0.1, 0.9, -0.12, 0, 0))
    roar = (add({"Head": (0.36, 0, 0), "Jaw": (-0.72, 0, 0), "Dorsal": (-0.10, 0, 0)}, lr("Pec", y=-0.2, z=0.60), lr("PecTip", z=0.3), lr("Brow", x=-0.18)), (0, 0.7, -0.8, 0.12, 0, 0))
    p, r = keys(t, (0, a), (0.14, jolt, ease_out), (0.34, dip), (0.50, roar, back_out), (0.82, roar), (1, z))
    w = shiver(t, 0.44, 0.94, 8)
    p = add(p, {"Head": (0, 0.13 * w, 0.05 * w), "Mid": (0, -0.14 * w, 0), "TailBase": (0, -0.2 * w, 0), "Tail": (0, -0.34 * w, 0), "Jaw": (0.05 * w, 0, 0)})
    p["Whorl"] = (-0.7 * smooth(t / 0.34) + (TAU * 2 + 0.7 + z[0]["Whorl"][0]) * smooth((t - 0.36) / 0.58), 0, 0)  # a roar and two turns of the saw
    return p, r


def hel_attack(t):
    rest = hel_swim(0, 0.6)
    coil = (add({"Head": (0.32, 0, 0), "Jaw": (-0.85, 0, 0), "Mid": (0, 0.30, 0), "TailBase": (0, 0.42, 0), "Tail": (0, 0.6, 0)},
                lr("Pec", y=-0.2, z=0.55), lr("PecTip", z=0.3), lr("Brow", x=-0.16)), (0, 0.9, 2.2, 0.20, 0, 0))
    lunge = (add({"Head": (0.26, 0, 0), "Jaw": (-0.78, 0, 0), "Mid": (0, -0.22, 0), "TailBase": (0, -0.36, 0), "Tail": (0, -0.55, 0)},
                 lr("Pec", y=0.55, z=-0.1), lr("Brow", x=-0.16)), (0, 0.4, -2.4, -0.02, 0, 0))
    bite = (add({"Head": (-0.12, 0, 0), "Jaw": (0.10, 0, 0)}, lr("Pec", y=0.4), lr("Brow", x=-0.2)), (0, 0.9, -3.3, -0.12, 0, 0))
    p, r = keys(t, (0, rest), (0.30, coil, ease_out), (0.36, coil), (0.46, lunge, ease_in), (0.50, bite, ease_in), (0.80, bite), (1, rest))
    if t > 0.5:  # it grinds: a hard fast buzz through the whole body
        w = settle(t, 0.5, 11, 0.20)
        p = add(p, {"Head": (0.09 * w, 0.16 * w, 0.06 * w), "Jaw": (-0.10 * abs(w), 0, 0), "Mid": (0, -0.2 * w, 0), "TailBase": (0, -0.24 * w, 0), "Tail": (0, -0.34 * w, 0)})
    spin0 = rest[0]["Whorl"][0]
    p["Whorl"] = (spin0 - 1.1 * ease_out(t / 0.28) + (TAU * 3 + 1.1) * smooth((t - 0.28) / 0.66), 0, 0)
    return p, r


HEL_CLIPS = clipset("HelicoprionClips", (hel_swim, hel_chase, hel_idle, hel_sleep, hel_attack, hel_wake), (1.6, 0.64, 3.6, 4.2))


# ================================================================ 2. DUNKLEOSTEUS
def dunkleosteus():
    b = [
        solid("Body", None, (0, 17, 0), 22, (6, 29), (-5, 10)),
        solid("ShieldTop", "Body", (0, 29, 0), 14, (28.6, 31.6), (-4, 9)),
        shape("Keel", "ShieldTop", (0, 31, 2), "side", 0, 3, [(-4, 30), (-2, 34), (1, 34), (2, 32.5), (4, 36), (8, 36), (9.6, 38), (11, 38), (9, 30)]),
        solid("Neck", "Body", (0, 18, -4), 17, (9, 27), (-9, -3)),
        solid("Head", "Body", (0, 21, -7), 20, (10, 29), (-25, -7)),
        solid("HeadTop", "Head", (0, 29, -10), 13, (28.6, 31), (-22, -8.5)),
        solid("Snout", "Head", (0, 20, -24), 15, (15, 26), (-28.5, -24)),
        solid("Jaw", "Head", (0, 10.5, -9), 17, (2, 9.4), (-23.5, -8)),
        solid("Chin", "Jaw", (0, 6, -23), 12, (1, 8), (-27.4, -22.5)),
        solid("Mid", "Body", (0, 17, 9), 14, (9, 26), (9, 21)),
        solid("TailBase", "Mid", (0, 18, 20), 8, (13, 23), (20, 31)),
        shape("Tail", "TailBase", (0, 18, 30), "side", 0, 2.2, [(29, 22), (34, 27), (44, 38), (49, 38), (45, 28), (42, 21), (41, 12), (37, 6), (34, 8), (33, 13), (29, 15)]),
        shape("Dorsal", "Mid", (0, 25, 11), "side", 0, 2.2, [(10, 24), (13, 32), (17, 35), (21, 34), (22, 28), (21, 24)]),
    ]
    b += solids("Cheek", "Head", (10, 16, -8), (9.5, 11.8), (9, 19.4), (-20, -7.5))
    b += solids("Knob", "Body", (11, 21, -6), (10.4, 13.2), (18.4, 23.6), (-9.2, -4))
    # guillotine: a fang and a long blade in each half jaw; the lower ones shut inside the upper ones
    b += shapes("BladeTop", "Head", (6.2, 16, -24), "side", 6.4, 2.4, [(-29.6, 16.4), (-29.6, 6.6), (-28, 5), (-25.6, 9.6), (-23.6, 11.4), (-19.6, 9.4), (-14, 11), (-14, 16.4)])
    b += shapes("BladeLow", "Jaw", (3.8, 8, -22), "side", 3.7, 2.2, [(-26.6, 5), (-26.6, 14.4), (-25.2, 15.8), (-23, 11.6), (-20.6, 10), (-16.6, 12.4), (-12, 9.6), (-12, 5)])
    b += shapes("Brow", "Head", (10, 26, -10), "side", 10.4, 2.6, [(-25.6, 22.4), (-25.6, 25.8), (-16, 29.8), (-10, 29.8), (-10, 27), (-17, 26.4)])
    b += shapes("Pec", "Body", (10.4, 9, 1), "top", 9, 2, [(9.6, -3), (18, 0), (25, 6), (28, 12), (25, 13.4), (17, 11), (9.6, 7)])
    b += shapes("Pelvic", "Mid", (6, 11, 14), "top", 11, 1.6, [(5.4, 11), (11, 14), (14, 19), (10, 20), (5.4, 17)])
    return b


def bone_plates(c, P, *lines):
    """bone armour drawn plate by plate: rust-dark roof plates, pale walls, each line a groove with a lit lower lip.
    lines = polylines in face pixels (on front, back, top and bottom faces they are mirrored)"""
    roof = c.face == "top"
    for j in range(c.h):
        for i in range(c.w):
            if not c.on(i, j):
                continue
            x, y, z = c.at(i, j)
            q = h2("bone", math.floor(abs(x)), math.floor(y), math.floor(z))
            col = (P["roof"] if q > 0.14 else P["roof2"]) if roof else (P["bone"] if q > 0.10 else P["worn"])
            if not roof and j >= c.h - 2:
                col = P["worn"]
            c.put(i, j, col)
    for ln in lines:
        both_ = [ln] if c.side else [ln, [(c.w - 1 - i, j) for i, j in ln]]
        for m in both_:
            seam_line(c, [(i, j + 1) for i, j in m], P["rooflit"] if roof else P["lit"])
        for m in both_:
            seam_line(c, m, P["roof3"] if roof else P["seam"])


def dunk_skin(c, name, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if name[:5] == "Blade":
        allbright(c, IVORY)
        for j in range(c.h):
            for i in range(c.w):
                x, y, z = c.at(i, j)
                gum = y > 14.2 if name[:8] == "BladeTop" else y < 7.6
                if gum:
                    c.put(i, j, P["gum"], True)
                elif c.on(i, j) and not c.on(i + 1, j):
                    c.put(i, j, P["worn"], True)
        return
    if name in ("Body", "Head", "HeadTop", "ShieldTop", "Snout", "Jaw", "Chin", "Keel") or name[:5] == "Cheek":
        w, h = c.w, c.h
        lines = {
            ("Head", "side"): [[(0, 12), (4, 13), (11, 13), (w - 1, 9)], [(12, 0), (13, 4), (w - 1, 6)]],
            ("Head", "front"): [[(0, 6), (5, 4)]],
            ("Head", "top"): [[(w // 2, 0), (w // 2, h - 1)], [(2, 3), (4, 10), (0, 14)]],
            ("HeadTop", "top"): [[(w // 2, 0), (w // 2, h - 1)], [(0, 5), (4, 7), (w // 2, 5)]],
            ("Snout", "front"): [[(5, 0), (5, 2), (w // 2 - 1, 5)]],
            ("Snout", "top"): [[(w // 2, 0), (w // 2, h - 1)]],
            ("Body", "side"): [[(0, 6), (6, 9), (w - 4, 8)], [(6, 9), (4, 16), (6, h - 1)]],
            ("Body", "top"): [[(w // 2, 0), (w // 2, h - 1)], [(0, 7), (5, 9), (w // 2, 7)]],
            ("ShieldTop", "top"): [[(0, 6), (4, 8), (w // 2, 6)]],
            ("Jaw", "side"): [[(5, 1), (7, 4), (6, h - 1)]],
            ("Chin", "front"): [[(w // 2, 2), (w // 2, h - 1)]],
        }.get((name, "side" if c.side else c.face), [])
        bone_plates(c, P, *lines)
        if name in ("HeadTop", "ShieldTop") and c.face != "top":
            c.fill(P["roof"])
            c.row(0, P["rooflit"])
        if name in ("Head", "Body") and c.face in ("left", "right", "front"):  # the rust of the roof runs down over the eyes
            e = 3 if name == "Head" else 4
            for i in range(c.w):
                k = e + (1 if (i // 3) % 2 else 0) - (1 if i % 3 == 0 else 0)
                for j in range(k):
                    c.put(i, j, P["roof"] if j < k - 1 else P["roof2"])
            c.row(0, P["rooflit"])
        if name == "Keel":
            c.fill(P["lit"])
            rimmed(c, P["worn"], P["bone"])
        if c.face == "back" and name in ("Body", "Head"):
            c.fill(P["roof3"])
        if name == "Body" and c.side:  # the shield ends in a scalloped edge over the soft tail
            for j in range(h):
                c.put(w - 1, j, P["seam"] if j % 4 == 3 else P["lit"])
                c.put(w - 2, j, P["seam"] if j % 4 == 3 else P["worn"])
                c.put(w - 3, j, P["seam"])
        if name == "Head":
            if c.face == "bottom":
                c.fill(P["mouth"])
                c.stripes(mul(P["mouth"], 0.75), 3, 1, vertical=False)
            elif c.side:
                for j in range(1, 13):  # the eye: four curved bones make a ring round it, set in a dark socket
                    for i in range(0, 13):
                        d = math.hypot(i - 6, j - 7)
                        if d < 5.7:
                            q = math.floor((math.atan2(j - 7, i - 6) / TAU + 1.125) * 4) != math.floor((math.atan2(j - 6, i - 6) / TAU + 1.125) * 4)
                            c.put(i, j, P["roof3"] if d > 4.9 or d < 3.7 else P["seam"] if q and d > 4.2 else P["lit"])
                c.rect(0, -1, c.w, 1, P["gum"])
        if name[:5] == "Cheek" and c.side:
            c.border(P["seam"])
            c.rect(1, 1, w - 2, 1, P["lit"])
            seam_line(c, [(3, 4), (w - 4, 6)], P["worn"])
        if name == "Snout":
            if c.face == "front":
                c.rect(0, 0, w, 2, P["roof"])
                c.rect(w // 2 - 1, 0, 3, 6, P["roof"])
                c.rect(3, 5, 2, 2, P["mouth"])
                c.rect(c.w - 5, 5, 2, 2, P["mouth"])
                c.rect(3, 4, 2, 1, P["seam"])
                c.rect(c.w - 5, 4, 2, 1, P["seam"])
            if c.face == "bottom":
                c.fill(P["mouth"])
            elif c.face != "top":
                c.row(-1, P["gum"])
        if name in ("Jaw", "Chin"):
            if c.face == "top":
                c.fill(P["mouth"])
                if name == "Jaw":
                    c.rect(c.w // 2 - 2, 3, 5, c.h - 4, P["tongue"])
            elif c.face != "bottom":
                c.row(0, P["gum"])
        return
    if name[:4] == "Knob":
        c.fill(P["brass"])
        c.border(mul(P["brass"], 0.7))
        c.put(1, 1, IVORY)
        return
    if name[:4] == "Brow":
        c.fill(P["roof"])
        rimmed(c, P["roof3"])
        for i in range(c.w):
            for j in range(c.h):
                if c.on(i, j) and not c.on(i, j - 1):
                    c.put(i, j, P["rooflit"])
        return
    if name == "Neck":
        c.fill(P["gum"])
        c.stripes(mul(P["gum"], 0.7), 3, 1, vertical=c.side)
        return
    if name in ("Tail", "Dorsal"):
        fin_skin(c, name, top, mix(top, belly, 0.4), back, root="f" if name == "Tail" else "d", every=3, rows=name == "Tail")
        return
    if name[:3] == "Pec" or name[:6] == "Pelvic":
        fin_skin(c, name, top, mix(top, belly, 0.4), back, root="s", every=3, rows=True)
        return
    hide(c, P, 14, 6)

    def blot(x, y, z):  # hide blotches, and rows of leathery bumps
        if y < 15 and c.face != "top" or c.face == "bottom":
            return None
        q = cloud(z if c.face != "front" else x, y if c.face != "top" else x + 50, 21, 3.4)
        return back if q > 0.62 else mix(top, belly, 0.35) if q < 0.24 else None
    c.each(blot)


DUNK = dict(top=(58, 84, 134), back=(32, 46, 88), belly=(166, 184, 206), bone=(244, 226, 184), worn=(218, 190, 140), lit=(255, 250, 226), seam=(150, 96, 70), roof=(150, 70, 52), roof2=(128, 56, 46), roof3=(72, 30, 36), rooflit=(204, 112, 74),
            gum=(168, 36, 52), mouth=(112, 14, 34), tongue=(226, 92, 104), brass=(226, 142, 52), lid=(206, 178, 126))
DUNK_TAIL = ["Mid", "TailBase", "Tail"]


def dunk_row(t, amp, n=1, base=0.0):
    return {"PecR": (0.22 * amp * s(n * t, -0.9), 0.10, base + 0.30 * amp * s(n * t)), "PecL": (0.22 * amp * s(n * t, -0.9), -0.10, -base - 0.30 * amp * s(n * t)),
            "PelvicR": (0, 0, 0.14 * amp * s(n * t, -1)), "PelvicL": (0, 0, -0.14 * amp * s(n * t, -1))}


def dunk_swim(t, amp=1.0, jaw=0.20):
    """a tank: the armour hardly moves, the tail does the work, and the jaw drops slowly and claps shut"""
    g = chomp(t, 0.72)
    clap = settle(t, 0.80, 6, 0.06) if t > 0.80 else 0.0
    clap *= 1 - smooth((t - 0.9) / 0.1)
    p = swish(t, DUNK_TAIL, 0.50 * amp, lag=0.85, grow=0.8)
    p = add(p, dunk_row(t, amp), {
        "Head": (0.10 * jaw / 0.2 * g + 0.04 * clap, 0.07 * amp * s(t, 0.5), 0), "Jaw": (-0.02 - jaw * g, 0, 0), "Dorsal": (0, 0, 0.09 * amp * s(t, -1.0)),
    }, lr("Brow", x=0.03 * s(t, 1.0)))
    return p, (0.10 * amp * s(t, 2.2), 0.16 * amp * s(t, 1.0), 0, 0.04 * amp * s(t, 0.3), 0.08 * amp * s(t, 3.7), 0.05 * amp * s(t, 0.4))


def dunk_chase(t):
    g = chomp(t, 0.62)
    p = swish(2 * t, DUNK_TAIL, 0.74, lag=0.95, grow=0.8)
    p = add(p, dunk_row(t, 1.5, 2), {"Head": (0.02 + 0.34 * g, 0.08 * s(2 * t, 0.8), 0), "Jaw": (-0.03 - 0.80 * g, 0, 0), "Dorsal": (0, 0, 0.14 * s(2 * t, -1.0))},
            lr("Pec", y=0.35), lr("Brow", x=-0.14))
    return p, (0.12 * s(2 * t, 2.2), 0.55 + 0.45 * g, 0.35 * s(t, 1.2), -0.06 + 0.10 * s(t, 2.4), 0.12 * s(2 * t, 3.7), 0.08 * s(t, 0.6))


def dunk_idle(t):
    p, r = dunk_swim(t, 0.4, 0.34)
    p = add(p, {"Head": (0.03 * s(t, 1.0), 0.20 * s(t, -0.4), 0)}, lr("Brow", x=0.10 * s(t, 2.0)))
    return p, r


def dunk_sleep(t):
    b, b2 = s(t), s(t, -1.0)
    p = {"Head": (-0.05 + 0.025 * b, 0.05, 0), "Jaw": (-0.02 - 0.05 * pulse(t, 1, 0, 1), 0, 0), "Mid": (0.02, 0.18, 0), "TailBase": (0.10, 0.28, 0), "Tail": (0.10, 0.34 + 0.05 * b2, 0),
         "Dorsal": (0, 0, 0.22)}
    p = add(p, lr("Pec", y=0.08, z=-0.12 - 0.03 * b2), lr("Pelvic", z=-0.3), lr("Brow", x=0.08))
    return p, (0, 0.10 + 0.06 * b, 0, -0.01, 0, 0.04)


def dunk_wake(t):
    a, z = dunk_sleep(0), dunk_idle(0)
    jolt = (add({"Head": (0.24, 0, 0), "Jaw": (-0.12, 0, 0), "Mid": (0, -0.2, 0), "TailBase": (0, -0.3, 0), "Tail": (0, -0.45, 0)}, lr("Pec", z=0.6), lr("Brow", x=0.22)), (0, 1.1, 0.7, 0.20, 0, 0))
    dip = (add({"Head": (-0.10, 0, 0), "Jaw": (0, 0, 0)}, lr("Pec", z=-0.1), lr("Brow", x=-0.12)), (0, 0.1, 0.8, -0.10, 0, 0))
    roar = (add({"Head": (0.46, 0, 0), "Jaw": (-1.05, 0, 0)}, lr("Pec", y=-0.2, z=0.55), lr("Brow", x=-0.16)), (0, 0.8, -0.7, 0.10, 0, 0))
    shut = (add({"Head": (-0.08, 0, 0), "Jaw": (0.02, 0, 0)}, lr("Pec", z=0.1), lr("Brow", x=-0.16)), (0, 0.3, -0.9, -0.08, 0, 0))
    p, r = keys(t, (0, a), (0.13, jolt, ease_out), (0.30, dip), (0.46, roar, back_out), (0.74, roar), (0.785, shut, ease_in), (0.86, shut), (1, z))
    w = shiver(t, 0.42, 0.76, 9)
    q = settle(t, 0.785, 7, 0.07) * (1 - smooth((t - 0.9) / 0.1))  # the clap rings through the armour
    return add(p, {"Head": (0.05 * q, 0.10 * w, 0.05 * w + 0.05 * q), "Mid": (0, -0.14 * w, 0), "TailBase": (0, -0.2 * w, 0), "Tail": (0, -0.3 * w + 0.15 * q, 0)}), r


def dunk_attack(t):
    rest = dunk_swim(0, 0.6)
    lift = (add({"Head": (0.56, 0, 0), "Jaw": (-1.20, 0, 0), "Mid": (0, 0.26, 0), "TailBase": (0, 0.40, 0), "Tail": (0, 0.55, 0)}, lr("Pec", y=-0.2, z=0.6), lr("Brow", x=-0.16)),
            (0, 1.3, 2.0, 0.22, 0, 0))
    lunge = (add({"Head": (0.50, 0, 0), "Jaw": (-1.20, 0, 0), "Mid": (0, -0.2, 0), "TailBase": (0, -0.34, 0), "Tail": (0, -0.5, 0)}, lr("Pec", y=0.5, z=0.1), lr("Brow", x=-0.16)),
             (0, 0.7, -2.6, 0.0, 0, 0))
    drop = (add({"Head": (-0.24, 0, 0), "Jaw": (0.05, 0, 0)}, lr("Pec", y=0.4), lr("Brow", x=-0.2)), (0, -0.1, -3.2, -0.14, 0, 0))
    jump = (add({"Head": (0.08, 0, 0), "Jaw": (-0.14, 0, 0)}, lr("Pec", y=0.2), lr("Brow", x=-0.18)), (0, 0.5, -2.5, 0.10, 0, 0))
    p, r = keys(t, (0, rest), (0.28, lift, ease_out), (0.36, lift), (0.465, lunge, ease_in), (0.5, drop, ease_in), (0.60, jump, ease_out), (0.68, drop, ease_in), (0.82, drop), (1, rest))
    w = settle(t, 0.5, 9, 0.09) * (1 - smooth((t - 0.85) / 0.15))
    return add(p, {"Head": (0, 0.05 * w, 0.10 * w), "Mid": (0, 0.16 * w, 0), "TailBase": (0, 0.22 * w, 0), "Tail": (0, 0.32 * w, 0), "Dorsal": (0, 0, 0.2 * w)}), r


DUNK_CLIPS = clipset("DunkleosteusClips", (dunk_swim, dunk_chase, dunk_idle, dunk_sleep, dunk_attack, dunk_wake), (2.0, 0.7, 3.6, 4.4))


# ================================================================ 3. GIANT AMMONITE
AMM_Y, AMM_R, AMM_W, AMM_A = 27.0, 24.0, 1.9, math.radians(86)  # middle height, radius at the mouth, growth per turn, where the mouth is


def coil(z, y):
    """where a point lies on the coil: (radius, outer radius there, whorl number, 0..1 across the whorl, total turn)"""
    r = math.hypot(z, y - AMM_Y)
    th = (math.atan2(AMM_Y - y, -z) - AMM_A) % TAU
    R = AMM_R * AMM_W ** (-th / TAU)
    k = max(0, math.floor(math.log(R / max(r, 0.4)) / math.log(AMM_W)))
    out = R / AMM_W ** k
    return r, R, k, (r - out / AMM_W) / (out - out / AMM_W), th + TAU * k


def coil_mask(test):
    """cuts the shell layers; returns the mask and its lowest corner"""
    n = 30
    cells = [[test(i + 0.5, AMM_Y + n - j - 0.5) for i in range(-n, n)] for j in range(2 * n)]
    js = [j for j, r in enumerate(cells) if any(r)]
    iz = [i for i in range(2 * n) if any(r[i] for r in cells)]
    rows = ["".join("#" if v else "." for v in r[iz[0]:iz[-1] + 1]) for r in cells[js[0]:js[-1] + 1]]
    return rows, AMM_Y + n - js[-1] - 1, iz[0] - n


def shell_layer(name, parent, test, thick):
    m, y, z = coil_mask(test)
    return cut(name, parent, (0, AMM_Y, 0), m, 0, y, z, thick=thick)


def rib(turn):
    return (turn / TAU * 15) % 1


def ammonite():
    b = [
        shell_layer("Shell", None, lambda z, y: coil(z, y)[0] < coil(z, y)[1], 10),
        shell_layer("Bulge", "Shell", lambda z, y: coil(z, y)[2] == 0 and 0.10 < coil(z, y)[3] < 0.84, 15),
        shell_layer("Keel", "Shell", lambda z, y: 0.80 < coil(z, y)[0] / coil(z, y)[1] < 1.02 + (0.095 if (coil(z, y)[4] / TAU * 9) % 1 < 0.42 else 0), 5),
        shell_layer("Inner", "Shell", lambda z, y: coil(z, y)[0] < coil(z, y)[1] / AMM_W * 0.93, 12),
        solid("Lip", "Shell", (0, 9, -1), 17, (1.4, 15.4), (-5, -1)),
        solid("Head", "Shell", (0, 9, -3), 11, (3.4, 13.6), (-16, -4)),
        solid("Hood", "Head", (0, 14, -4), 14, (13, 17), (-17.4, -4.5)),
        solid("Beak", "Head", (0, 9, -15), 5, (6.4, 11), (-18.4, -15)),
        solid("Siphon", "Head", (0, 3.4, -6), 5, (0.8, 4.4), (-15, -5)),
    ]
    b += solids("Eye", "Head", (5, 9, -9), (5, 9.4), (4.2, 13), (-15, -6))
    b += solids("Lid", "Eye*", (9, 12, -10), (6, 10.6), (10.8, 14), (-16, -5.4))
    for k, (x, y) in enumerate(((2.6, 12.4), (4.8, 9.2), (4.6, 5.4), (1.9, 3.6))):
        g = 4.4 if k < 3 else 3.8
        ln = (11, 11) if k < 3 else (12, 13)
        b += solids(f"T{k + 1}A", "Head", (x, y, -15.5), (x - g / 2, x + g / 2), (y - g / 2, y + g / 2), (-16 - ln[0], -15))
        b += solids(f"T{k + 1}B", f"T{k + 1}A*", (x, y, -15.5 - ln[0]), (x - g * 0.36, x + g * 0.36), (y - g * 0.36, y + g * 0.36), (-16 - ln[0] - ln[1], -15.4 - ln[0]))
    b += solids("WhipA", "Head", (5.6, 7.8, -14), (4.8, 6.6), (6.9, 8.7), (-31, -14))
    b += shapes("WhipB", "WhipA*", (5.7, 7.8, -30.6), "side", 5.7, 1.7, [(-31, 7), (-31, 8.8), (-42, 8.8), (-44, 10.6), (-48, 10), (-49, 7.8), (-47, 6), (-43, 5.8), (-41, 7)])
    return b


def shell_colour(P, z, y):
    r, R, k, v, turn = coil(z, y)
    q = rib(turn)
    if v < 0.15 or r < 1.4:
        return P["suture"]
    flame = cloud(turn * 2.2, v * 2.0, 5, 1.1)
    base = P["flame"] if flame > 0.54 + 0.12 * (1 - v) else P["shell"]
    if q < 0.24:
        return mix(base, P["suture"], 0.45)
    if q < 0.55:
        return mix(base, P["pearl"], 0.62)
    return mix(base, P["pearl"], 0.12 if v < 0.75 else 0.0)


def ammonite_skin(c, name, P):
    if name in ("Shell", "Bulge", "Keel", "Inner"):
        def f(x, y, z):
            return shell_colour(P, z, y)
        c.each(f)
        if name == "Keel":
            c.each(lambda x, y, z: P["horn"] if coil(z, y)[0] / coil(z, y)[1] > 1.0 else None)
        return
    if name == "Lip":
        c.fill(P["pearl"])
        c.border(P["horn"])
        if c.face == "front":
            c.rect(1, 1, c.w - 2, c.h - 2, P["dark"])
        return
    if name[:3] == "Lid":  # bushy white eyebrows on heavy lids
        c.fill(P["brow"])
        c.stripes(mul(P["brow"], 0.82), 3, 1, start=1, vertical=c.face not in ("top", "bottom"))
        c.row(-1, mul(P["brow"], 0.75))
        return
    if name == "Beak":
        c.fill(P["dark"])
        c.row(0, mix(P["dark"], P["pearl"], 0.35))
        return
    if name[0] == "T" and name[1].isdigit() or name[:4] == "Whip":
        beard = name[1] in "4"
        a, b = (P["brow"], mul(P["brow"], 0.84)) if beard and name[2] == "B" else (P["skin"], P["deep"])
        for j in range(c.h):
            for i in range(c.w):
                x, y, z = c.at(i, j)
                n = math.floor(-z)
                col = b if n % 4 == 0 else a
                if beard and name[2] == "A":
                    col = mix(col, P["brow"], min(1, max(0, (-z - 17) / 9)))
                if c.face == "bottom" and n % 4 == 2 and not beard:
                    col = P["pale"]
                if name[:5] == "WhipB" and z < -41.4:
                    col = P["pale"] if (i + j) % 3 else P["horn"]
                c.put(i, j, col)
        return
    c.fill(P["skin"])

    def freckle(x, y, z):
        q = cloud(z + 3 * abs(x), y + x, 8, 2.6)
        return P["deep"] if q > 0.70 else P["pale"] if q < 0.20 else None
    if name in ("Head", "Hood"):
        c.each(freckle)
    if name == "Hood":
        if c.face == "top":
            c.stripes(P["horn"], 4, 1, start=2, vertical=False)
        else:
            c.row(-1, P["deep"])
            c.row(0, P["horn"])
    if name == "Siphon":
        c.fill(P["pale"])
        if c.face == "front":
            c.rect(1, 1, c.w - 2, c.h - 2, P["dark"])
    if name[:3] == "Eye":
        if c.side:
            c.fill(P["pale"])
            c.border(P["deep"])
        else:
            c.row(-1, P["deep"])


AMM = dict(shell=(240, 158, 66), pearl=(255, 238, 196), flame=(178, 62, 44), suture=(92, 34, 36), horn=(255, 206, 104), skin=(226, 96, 128), deep=(150, 44, 96), pale=(255, 190, 190),
           dark=(60, 18, 44), brow=(250, 246, 236), lid=(226, 96, 128))
OUTS = {"1": (0.36, 0.93), "2": (0.94, 0.34), "3": (0.92, -0.40), "4": (0.30, -0.95)}


def reach(a, b=None, droop=(0.0, 0.0), sway=None):
    """all eight arms: a, b = how far the first and second half bend away from the mouth (- = in). Numbers or
    functions of (arm, side). droop = both halves sag, sway(k, sd, half) -> (rx, ry) on top"""
    out = {}
    b = a if b is None else b
    for k, (ux, uy) in OUTS.items():
        for sd, sg in (("L", -1), ("R", 1)):
            for h, q, d in (("A", a, droop[0]), ("B", b, droop[1])):
                v = q(int(k), sg) if callable(q) else q
                e = sway(int(k), sg, h) if sway else (0, 0)
                out[f"T{k}{h}{sd}"] = (v * uy + d + e[0], -v * ux * sg + e[1], 0)
    return out


def whips(a, b, sag=0.0, t=0.0, amp=0.0, n=1):
    out = {}
    for sd, sg, ph in (("L", -1, 0.0), ("R", 1, 1.9)):
        out["WhipA" + sd] = (sag + amp * s(n * t, ph), -sg * a + 0.6 * amp * s(n * t, ph + 1.2), 0)
        out["WhipB" + sd] = (-0.4 * sag + 1.5 * amp * s(n * t, ph - 1.1), -sg * b + amp * s(n * t, ph), 0)
    return out


def curling(t, amp, n=1):
    return lambda k, sg, h: (amp * s(n * t, k * 1.3 + sg - (1.2 if h == "B" else 0)), 0.7 * amp * s(n * t, k * 0.9 + 2 * sg - (1.2 if h == "B" else 0)))


def amm_swim(t, amp=1.0):
    """jets along: the arms bloom, then snap shut and the whole shell surges and rocks after it"""
    g = pulse(t, 1, 0.0, 1.4)
    q = pulse(t, 1, -0.9, 1.4)
    p = add(reach(0.10 + 0.46 * amp * g, -0.10 + 0.40 * amp * q, (0, 0), curling(t, 0.10)), whips(0.45 + 0.3 * g, -0.25 + 0.2 * q, -0.1, t, 0.12), {
        "Head": (0.05 * s(t, 0.5), 0.05 * s(t, 1.4), 0), "Hood": (0.05 + 0.10 * g, 0, 0), "Siphon": (0.16 * g, 0, 0), "Beak": (0.1 * g, 0, 0),
    }, lr("Lid", x=0.05 * s(t, 2)))
    return p, (0.08 * amp * s(t, 1.2), 1.75 + 0.34 * amp * s(t, -0.6), 0.32 * amp * s(t, 0.4), 0.09 * amp * s(t, 0.2), 0.05 * amp * s(t, 2), 0.05 * amp * s(t, 1.0))


def amm_chase(t):
    g = pulse(t, 1, 0.0, 1.2)
    q = pulse(t, 1, -0.9, 1.2)
    p = add(reach(0.16 + 0.80 * g, -0.20 + 0.75 * q, (0, 0), curling(t, 0.12, 2)), whips(0.25 + 0.6 * g, 0.1 + 0.4 * q, 0.22, t, 0.15, 2), {
        "Head": (0.12 * s(t, 0.5), 0.08 * s(t, 1.4), 0), "Hood": (0.10 + 0.22 * g, 0, 0), "Siphon": (0.3 * g, 0, 0)}, lr("Lid", x=-0.10, z=-0.10))
    return p, (0.14 * s(t, 1.2), 2.3 + 0.6 * s(t, -0.6), 0.75 * s(t, 0.4), -0.10 + 0.20 * s(t, 0.2), 0.08 * s(t, 2), 0.10 * s(t, 1.0))


def amm_idle(t):
    """thinks: strokes its beard with one arm, the shell rolls a little as it breathes"""
    k = pulse(t, 1, 0.6, 3)
    p = add(reach(0.14, 0.02, (0, 0), curling(t, 0.09)), whips(0.5, -0.2, -0.15, t, 0.13), {
        "Head": (-0.04 + 0.05 * s(t), 0.12 * s(t, 0.7), 0.05 * s(t)), "Hood": (0.05 + 0.04 * s(t), 0, 0),
        "T3AR": (-0.30 * k, 0.45 * k, 0), "T3BR": (-0.55 * k + 0.35 * k * s(5 * t), 0.35 * k, 0), "T4AL": (0.10 * k * s(5 * t, -0.8), 0, 0), "T4AR": (0.10 * k * s(5 * t, -0.8), 0, 0),
    }, lr("Lid", x=0.06 * s(t, 1.0), z=-0.08 * k))
    return p, (0, 1.35 + 0.16 * s(t, -0.6), 0, 0.05 + 0.045 * s(t), 0.03 * s(t, 1), 0.03 * s(t, 2))


def amm_sleep(t):
    """tucked in: hood down over the eyes, arms in a loose knot, the shell leaning on its side"""
    b = s(t)
    p = add(reach(-0.10, lambda k, sg: 0.34 if k > 2 else -0.45, (-0.12, 0.02 * b)), whips(0.12, 0.5, -0.32, t, 0.02), {
        "Head": (-0.10 + 0.02 * b, 0, 0), "Hood": (-0.30 + 0.05 * b, 0, 0), "Siphon": (0.05 + 0.08 * b, 0, 0)}, lr("Lid", z=-0.12))
    return p, (0, 0.62 + 0.05 * b, 0, 0.17 + 0.012 * b, 0, 0.16 + 0.012 * s(t, 0.6))


def amm_wake(t):
    a, z = amm_sleep(0), amm_idle(0)
    pop = (add(reach(0.75, 0.55), whips(0.9, 0.3), {"Head": (0.12, 0, 0), "Hood": (0.42, 0, 0)}, lr("Lid", z=0.40)), (0, 1.9, 0.5, 0.34, 0, 0))
    tuck = (add(reach(-0.02, -0.30), whips(0.2, -0.2), {"Head": (-0.12, 0, 0), "Hood": (-0.10, 0, 0)}, lr("Lid", z=-0.10)), (0, 1.2, 0.8, -0.12, 0, 0))
    scold = (add(reach(0.95, 0.70), whips(1.1, 0.5, 0.3), {"Head": (0.10, 0, 0), "Hood": (0.45, 0, 0), "Siphon": (0.4, 0, 0)}, lr("Lid", x=-0.16, z=-0.12)), (0, 2.1, -0.7, 0.26, 0, 0))
    p, r = keys(t, (0, a), (0.14, pop, back_out), (0.34, tuck), (0.50, scold, back_out), (0.80, scold), (1, z))
    w = shiver(t, 0.44, 0.94, 6)
    p = add(p, {"Head": (0, 0.14 * w, 0)}, {f"T{k}{h}{sd}": (0, 0.16 * w * (1.6 if h == "B" else 1), 0) for k in "1234" for h in "AB" for sd in "LR"},
            {"WhipAR": (0.3 * w, 0, 0), "WhipBR": (0.5 * shiver(t, 0.47, 0.96, 6), 0, 0), "WhipAL": (-0.3 * w, 0, 0), "WhipBL": (-0.5 * shiver(t, 0.47, 0.96, 6), 0, 0)})
    return p, shift(r, 0, 0, 0, 0, 0.05 * w, 0.13 * w)


def amm_attack(t):
    rest = amm_swim(0, 0.6)
    bud = (add(reach(-0.10, -0.06), whips(0.0, 0.0), {"Head": (0.05, 0, 0), "Hood": (-0.06, 0, 0)}, lr("Lid", x=-0.16, z=-0.10)), (0, 1.4, 2.4, 0.66, 0, 0))
    bloom = (add(reach(1.15, 0.75), whips(1.2, 0.5), {"Head": (0.05, 0, 0), "Hood": (0.5, 0, 0), "Siphon": (0.5, 0, 0)}, lr("Lid", x=-0.16, z=-0.10)), (0, 2.0, -2.0, -0.05, 0, 0))
    grab = (add(reach(0.42, -0.85), whips(0.55, -1.0), {"Head": (-0.10, 0, 0), "Hood": (0.05, 0, 0), "Beak": (-0.3, 0, 0)}, lr("Lid", x=-0.16, z=-0.12)), (0, 1.9, -3.1, -0.24, 0, 0))
    p, r = keys(t, (0, rest), (0.30, bud, ease_out), (0.36, bud), (0.45, bloom, ease_in), (0.5, grab, ease_in), (0.80, grab), (1, rest))
    w = settle(t, 0.5, 6, 0.14) * (1 - smooth((t - 0.85) / 0.15))
    p = add(p, {"Head": (0.06 * w, 0.14 * w, 0)}, {f"T{k}B{sd}": (0.14 * w, 0.14 * w, 0) for k in "1234" for sd in "LR"})
    return p, shift(r, 0, 0, 0, 0.08 * w, 0, 0.12 * w)


AMM_CLIPS = clipset("AmmoniteClips", (amm_swim, amm_chase, amm_idle, amm_sleep, amm_attack, amm_wake), (2.2, 0.9, 4.4, 4.6))


# ================================================================ 4. TRILOBITE KING
def cephalon():
    """the head shield: a broad crescent whose corners run back into long spines"""
    right = [(0, -27), (7, -26.4), (13, -23.6), (17, -18.6), (19, -12), (20.4, -4), (21, 6), (20, 6), (17.6, -3), (15, -9.4), (0, -9.4)]
    return right + [(-x, z) for x, z in right[::-1]]


def pleura(w, z0, z1, n=2):
    """one ring of armour: n ribs a side, each running out into a long spine that hooks back"""
    d = (z1 - z0) / n
    right = [(0, z0)]
    for k in range(n):
        a, ww = z0 + d * k, w - 0.7 * k
        right += [(ww - 1.6, a), (ww + 1.4, a + d * 0.35), (ww + 4.4, a + d * 1.05), (ww + 5.4, a + d * 1.55), (ww + 3.4, a + d * 1.30), (ww + 0.2, a + d * 0.86), (ww - 2.2, a + d * 0.98)]
    right += [(0, z1)]
    return right + [(-x, z) for x, z in right[::-1]]


TRI_SEGS = [("SegA", 15.0, -11, -2, "Body", -3), ("Body", 15.6, -3, 7, None, 0), ("SegB", 14.4, 6, 15, "Body", 6.6), ("SegC", 12.0, 14, 22, "SegB", 14.6)]


def trilobite():
    b = []
    for n, w, z0, z1, par, jz in TRI_SEGS:
        b.append(shape(n, par, (0, 8, jz if par else 0), "top", 7.6, 5, pleura(w, z0, z1)))
        b.append(solid("Axis" + n[-1] if par else "AxisM", n, (0, 9, (z0 + z1) / 2), 13.4 if w > 14 else 11, (9, 15.6 if w > 14 else 14), (z0 + 0.4, z1 - 0.8)))
    tail = [(0, 21), (10, 21.4), (14.6, 27), (12, 27), (9.6, 26), (11, 33), (8.4, 32), (6.6, 29.6), (6, 37), (4, 36), (2.8, 31), (1.4, 42), (0, 42)]
    b += [
        shape("Tail", "SegC", (0, 8, 21.4), "top", 7, 4.4, tail + [(-x, z) for x, z in tail[::-1]]),
        solid("AxisT", "Tail", (0, 9, 23), 8, (8.4, 12.6), (21.6, 30)),
        shape("Head", "SegA", (0, 8, -10.4), "top", 8, 6.4, cephalon()),
        solid("Dome", "Head", (0, 9, -12), 14, (3.6, 17), (-28.6, -11)),
        solid("CrownF", "Dome", (0, 16, -18), 11, (15, 20), (-24.6, -22.6)),
        solid("Gem", "CrownF", (0, 19, -24), 3.2, (17.2, 20.4), (-25.8, -23.6), glow=(255, 30, 84), light=12),
        solid("Jaw", "Dome", (0, 5, -22), 9, (1.8, 4.4), (-28, -20)),
    ]
    F = [(-5.6, 15.6), (-5.6, 25.4), (-4.6, 25.4), (-2.7, 20.6), (-1.4, 24), (-1.1, 28.6), (1.1, 28.6), (1.4, 24), (2.7, 20.6), (4.6, 25.4), (5.6, 25.4), (5.6, 15.6)]
    S = [(-23, 15.6), (-23, 20.4), (-20.6, 20.6), (-18.6, 26), (-17.4, 26), (-15.4, 20.6), (-13, 20.4), (-13, 15.6)]
    b[-3] = shape("CrownF", "Dome", (0, 16, -18), "front", -23.6, 2, F)
    b.append(shape("CrownB", "CrownF", (0, 16, -18), "front", -13.4, 2, F))
    b += shapes("CrownS", "CrownF", (0, 16, -18), "side", 5.0, 2, S)
    b += solids("Eye", "Head", (10, 11, -17), (7.4, 13.4), (10, 18), (-23.4, -16.4))
    for k, (n, x, z0, z1) in enumerate((("Head", 11, -20, -12.6), ("SegA", 11.4, -11, -3), ("Body", 12, -2, 6), ("SegB", 11, 7, 14.6), ("SegC", 8.6, 15, 21.6))):
        d = (z1 - z0) / 2
        legs = [[(x - 1, z0 + d * q + 0.4), (x + 8, z0 + d * q + 0.4), (x + 12.4, z0 + d * q + 2.2), (x + 12, z0 + d * q + 3.4), (x + 7, z0 + d * q + 2.6), (x - 1, z0 + d * q + 2.6)] for q in (0, 1)]
        b += shapes(f"Leg{k + 1}", n, (x, 5.6, (z0 + z1) / 2), "top", 5.2, 1.8, *legs)
    b += solids("Ant", "Head", (9, 9.6, -24), (8.1, 9.9), (8.8, 10.6), (-36, -23.6))
    b += solids("AntB", "Ant*", (9, 9.7, -35.6), (8.4, 9.6), (9.2, 10.4), (-47, -35.4))
    return b


def trilobite_skin(c, name, P):
    top, back, hi, gold, belly = P["top"], P["back"], P["hi"], P["gold"], P["belly"]
    if name[:5] == "Crown":
        c.fill(gold)
        for j in range(c.h):
            for i in range(c.w):
                y = c.at(i, j)[1]
                if y < 16.8:
                    c.put(i, j, P["gold2"])
                elif y < 17.9:
                    c.put(i, j, P["jewel"] if (i % 3 == 1) and name != "CrownF" else gold, name != "CrownF" and i % 3 == 1)
                elif c.on(i, j) and not c.on(i, j - 1):
                    c.put(i, j, IVORY, True)
                elif c.on(i, j) and not c.on(i + 1, j):
                    c.put(i, j, P["gold2"])
        return
    if name[:3] == "Leg" or name[:3] == "Ant":
        for j in range(c.h):
            for i in range(c.w):
                x, _, z = c.at(i, j)
                x = abs(x)
                n = math.floor(x if name[:3] == "Leg" else z)
                c.put(i, j, P["leg2"] if n % 4 == 0 else P["leg"])
                if name[:3] == "Leg" and x > float(P["legx"][name[3]]) + 9:
                    c.put(i, j, IVORY)
        return
    if name in ("SegA", "Body", "SegB", "SegC", "Tail"):
        c.fill(belly if c.face == "bottom" else top)
        if c.face == "top":
            z0 = next((q[2] for q in TRI_SEGS if q[0] == name), 21)
            d = next(((q[3] - q[2]) / 2 for q in TRI_SEGS if q[0] == name), 3.4)

            def f(x, y, z):  # a groove between the ribs, a lit front edge on each, gold on the spines
                k = (z - z0) % d
                if name != "Tail":
                    return back if k > d - 1.15 else hi if k < 1.0 else mix(top, back, 0.35) if abs(x) > 11 else top
                k = (z - 21 - 0.22 * abs(x)) % 3.6
                return back if k > 2.5 else hi if k < 1 else top
            c.each(f)
        else:
            c.each(lambda x, y, z: P["rib"] if math.floor(z + 0.1 * abs(x)) % 4 < 2 and abs(x) < 11 else None)
        wide = next((q[1] for q in TRI_SEGS if q[0] == name), 9)
        for j in range(c.h):  # every spine is dipped in gold
            for i in range(c.w):
                x, y, z = c.at(i, j)
                if abs(x) > wide + 3.2 or name == "Tail" and (z > 32 or abs(x) > 12):
                    c.put(i, j, gold)
                elif c.on(i, j) and abs(x) > wide - 1:
                    c.put(i, j, top if c.on(i, j - 1) else hi)
        return
    if name == "Head":
        c.fill(belly if c.face == "bottom" else top)
        if c.face == "top":
            c.each(lambda x, y, z: mix(top, back, 0.55) if cloud(abs(x), z, 3, 2.6) > 0.62 else None)
            rimmed(c, back, gold)
            c.each(lambda x, y, z: gold if z > -3 and abs(x) > 15 else None)
        elif c.face == "bottom":
            c.each(lambda x, y, z: P["rib"] if math.floor(0.3 * x * x / 8 - z) % 4 < 2 and abs(x) < 14 else None)
        return
    if name[:4] == "Axis":
        c.fill(back if c.face in ("front", "back") else top)
        if c.face == "top":
            c.stripes(back, 4 if name != "AxisT" else 3, 1, start=3 if name != "AxisT" else 2, vertical=False)
            c.stripes(hi, 4 if name != "AxisT" else 3, 1, start=0, vertical=False)
            m = c.w // 2
            for j in range(1, c.h, 4):
                c.rect(m - (0 if c.w % 2 else 1), j, 1 if c.w % 2 else 2, 1, gold)
        elif c.side:
            c.row(0, hi)
            c.row(-1, back)
        return
    if name == "Jaw":
        c.fill(P["leg"])
        if c.face == "top":
            c.fill(P["mouth"])
        elif c.face != "bottom":
            for i in range(0, c.w, 2):
                c.put(i, 0, IVORY, True)
        return
    if name[:3] == "Eye":
        c.fill(back)
        c.row(0, gold)
        c.row(-1, gold)
        return
    if name == "Dome":
        c.fill(top)
        c.each(lambda x, y, z: hi if h2("pit", math.floor(abs(x)), math.floor(y), math.floor(z)) < 0.10 else None)
        if c.face == "bottom":
            c.fill(belly)
        if c.face == "front":
            m = c.w // 2
            c.rect(m - 3, 3, 6, 4, hi)  # a big royal nose
            c.rect(m - 3, 6, 6, 1, back)
            c.rect(m - 2, 5, 1, 1, back)
            c.rect(m + 1, 5, 1, 1, back)
            c.rect(1, 8, c.w - 2, 4, P["mouth"])
            for i in range(1, c.w - 1, 2):
                c.put(i, 8, IVORY, True)
            for i in range(2, c.w - 2, 2):
                c.put(i, 11, IVORY, True)
            # a waxed gold moustache
            for i, j in ((m - 1, 7), (m - 2, 7), (m - 3, 8), (m - 4, 8), (m - 5, 7), (m - 6, 6), (m, 7), (m + 1, 7), (m + 2, 8), (m + 3, 8), (m + 4, 7), (m + 5, 6)):
                c.put(i, j, gold, True)
        elif c.side:
            c.rect(0, 0, 1, c.h, hi)
            c.rect(0, -1, c.w, 1, gold)


TRI = dict(top=(104, 70, 208), back=(56, 32, 132), hi=(164, 134, 250), belly=(148, 96, 176), rib=(206, 158, 214), gold=(255, 196, 56), gold2=(206, 126, 24), jewel=(80, 236, 220), leg=(255, 142, 84), leg2=(198, 76, 60),
           mouth=(96, 10, 52), legx={"1": 11, "2": 11.4, "3": 12, "4": 11, "5": 8.6}, lid=(104, 70, 208))
TRI_REST = both({"AntR": (0.50, -0.78, 0), "AntBR": (-0.55, -0.55, 0), **{f"Leg{k}R": (0, 0.24 - 0.12 * (k - 1), -0.40) for k in range(1, 6)}})


def march(t, beats, swing, lift, wave=1.15):
    """the legs step in a wave from tail to head, the two sides half a beat apart"""
    out = {}
    for k in range(1, 6):
        for sd, sg, off in (("L", -1, 0.0), ("R", 1, math.pi)):
            ph = TAU * beats * t + wave * k + off
            out[f"Leg{k}{sd}"] = (0.10 * math.cos(ph), sg * swing * math.sin(ph), sg * lift * max(0.0, math.cos(ph)))
    return out


def bend(front, rear=0.0):
    """+ front = rears the front half up; + rear = lifts the tail"""
    return {"SegA": (0.42 * front, 0, 0), "Head": (0.58 * front, 0, 0), "SegB": (-0.30 * rear, 0, 0), "SegC": (-0.34 * rear, 0, 0), "Tail": (-0.36 * rear, 0, 0)}


def crown_of(x=0.0, y=0.0, z=0.0):
    return {"CrownF": (x, y, z)}


def feel(t, amp, n=1, back=0.0):
    return {"AntR": (amp * s(n * t), -back + 0.8 * amp * s(n * t, 1.1), amp * s(n * t, 0.5)), "AntL": (amp * s(n * t, 2.0), back + 0.8 * amp * s(n * t, 0.1), amp * s(n * t, 1.4)),
            "AntBR": (1.3 * amp * s(n * t, -1.0), -0.6 * back + amp * s(n * t, 0.1), 0), "AntBL": (1.3 * amp * s(n * t, 1.0), 0.6 * back + amp * s(n * t, -0.9), 0)}


def tri_swim(t):
    """a royal procession: legs in waves, body rolling after them, the crown nodding"""
    w = lambda ph: 0.055 * s(2 * t, ph)
    p = add(TRI_REST, march(t, 2, 0.34, 0.34), feel(t, 0.16), crown_of(0.04 * s(2 * t, -1.0), 0, 0.05 * s(t, -0.6)), {
        "SegA": (w(0.0), 0.04 * s(t), 0), "Head": (w(-0.8), 0.07 * s(t, -0.4), 0), "SegB": (w(1.6), 0.05 * s(t, 2.6), 0), "SegC": (w(2.4), 0.07 * s(t, 2.1), 0), "Tail": (w(3.2), 0.09 * s(t, 1.6), 0),
        "Jaw": (-0.12 - 0.10 * s(2 * t), 0, 0)})
    return p, (0.10 * s(t), 0.20 + 0.12 * s(2 * t), 0, 0.02 * s(2 * t, 1), 0.04 * s(t, 0.4), 0.05 * s(2 * t, 0.5))


def tri_chase(t):
    """charges with its head down like a battering ram, spines rattling, the crown bouncing"""
    g = 0.5 + 0.5 * s(t)
    p = add(TRI_REST, march(t, 2, 0.62, 0.55, 1.3), bend(-0.30 + 0.42 * g, -0.10 + 0.55 * (1 - g)), feel(t, 0.22, 2, 0.75), crown_of(0.16 * s(t, -1.4), 0, 0.08 * s(2 * t)),
            {"Jaw": (-0.35 - 0.25 * s(2 * t), 0, 0), "Head": (0, 0.06 * s(2 * t, 0.5), 0)})
    return p, (0.10 * s(t), 0.80 + 0.55 * s(t, 0.3), 0.25 * s(t, 1.0), 0.03 + 0.13 * s(t, 1.8), 0.04 * s(t), 0.09 * s(2 * t, 0.9))


def tri_idle(t):
    k = pulse(t, 1, -0.4, 4)  # looks down its nose at you
    p = add(TRI_REST, bend(0.10 + 0.22 * k), feel(t, 0.20, 2), crown_of(0, 0, 0.03 * s(t)), {
        "Head": (0, 0.16 * s(t, 0.6), 0), "SegA": (0, 0.05 * s(t, 0.3), 0), "Jaw": (-0.10 - 0.08 * s(2 * t), 0, 0), "Tail": (0.05 * s(t), 0.08 * s(t, 1.5), 0),
        **{f"Leg{q}{sd}": (0, 0, sg * 0.26 * max(0.0, s(t, 0.6 * q + o)) ** 5) for q in range(1, 6) for sd, sg, o in (("L", -1, 0), ("R", 1, math.pi))}})
    return p, (0, 0.12 + 0.08 * s(t), 0, 0.02 * s(t), 0, 0.02 * s(t, 1))


def tri_sleep(t):
    """flat out with its legs tucked in and the crown slipped down over one eye"""
    b = s(t)
    p = add(both({"AntR": (-0.10, -0.75, 0), "AntBR": (0.06, -0.65, 0), **{f"Leg{k}R": (0, 0.20 - 0.10 * (k - 1), -0.06) for k in range(1, 6)}}), {
        "SegA": (-0.03 + 0.035 * b, 0, 0), "Head": (-0.05 + 0.03 * b, 0, 0), "SegB": (0.02 - 0.02 * b, 0, 0), "SegC": (0.04, 0, 0), "Tail": (0.05 - 0.03 * b, 0, 0), "Jaw": (0.04 - 0.05 * b, 0, 0),
        "CrownF": (0.30, 0.18, 0.44 + 0.03 * s(t, -0.8))})
    return p, (0, -0.25 + 0.06 * b, 0, 0, 0, 0)


def tri_wake(t):
    a, z = tri_sleep(0), tri_idle(0)
    pop = (add(TRI_REST, bend(0.5, 0.4), both({f"Leg{k}R": (0, 0, 0.75) for k in range(1, 6)}), {"CrownF": (-0.2, 0, -0.35), "AntR": (0.6, 0, 0), "AntL": (0.6, 0, 0)}), (0, 2.4, 0.4, 0.05, 0, 0))
    land = (add(TRI_REST, bend(-0.35, -0.1), {"CrownF": (0.12, 0, 0.12)}), (0, 0.0, 0.5, -0.04, 0, 0))
    rise = (add(TRI_REST, bend(1.35, 0.1), both({"Leg1R": (0, 0.25, 0.95), "Leg2R": (0, 0.15, 0.75), "Leg3R": (0, 0, 0.25), "AntR": (0.7, 0.3, 0)}), {"Jaw": (-0.75, 0, 0), "CrownF": (0, 0, 0)}), (0, 0.9, 0.3, 0.16, 0, 0))
    p, r = keys(t, (0, a), (0.13, pop, ease_out), (0.29, land, ease_in), (0.36, land), (0.52, rise, back_out), (0.82, rise), (1, z))
    k = hump(t, 0.40, 0.95)
    for q in range(1, 6):
        w = math.sin((t - 0.40) * TAU * 6 + q)
        p = add(p, {f"Leg{q}R": (0, 0.26 * k * w, 0.12 * k * w), f"Leg{q}L": (0, 0.26 * k * w, 0.12 * k * w)})
    w = shiver(t, 0.40, 0.95, 7)
    return add(p, {"Head": (0, 0.10 * w, 0), "Jaw": (0.2 * w, 0, 0), "Tail": (0, 0.2 * w, 0), "CrownF": (0, 0, 0.06 * w)}), r


def tri_attack(t):
    rest = (add(TRI_REST), (0, 0.2, 0, 0, 0, 0))
    rear = (add(TRI_REST, bend(1.15, -0.2), both({"Leg1R": (0, 0.3, 0.9), "Leg2R": (0, 0.2, 0.6), "AntR": (0.5, 0.2, 0)}), {"Jaw": (-0.7, 0, 0), "CrownF": (0.1, 0, 0)}), (0, 0.9, 2.0, 0.22, 0, 0))
    dive = (add(TRI_REST, bend(-0.40, 0.7), both({"Leg1R": (0, 0.5, 0.2), "Leg2R": (0, 0.4, 0.2), "AntR": (0, -0.7, 0)}), {"Jaw": (-0.4, 0, 0)}), (0, 0.9, -2.2, -0.10, 0, 0))
    toss = (add(TRI_REST, bend(0.85, 0.3), both({"AntR": (0.3, -0.5, 0), "Leg1R": (0, 0.3, 0.4)}), {"Jaw": (-0.1, 0, 0), "CrownF": (-0.18, 0, 0)}), (0, 0.8, -3.2, 0.12, 0, 0))
    slam = (add(TRI_REST, bend(-0.45, 0.2), {"Jaw": (0, 0, 0), "CrownF": (0.22, 0, 0)}), (0, -0.05, -2.9, -0.05, 0, 0))
    p, r = keys(t, (0, rest), (0.30, rear, ease_out), (0.35, rear), (0.45, dive, ease_in), (0.52, toss, back_out), (0.62, toss), (0.71, slam, ease_in), (0.82, slam), (1, rest))
    w = settle(t, 0.71, 7, 0.08) * (1 - smooth((t - 0.88) / 0.12)) + 0.5 * settle(t, 0.5, 8, 0.07) * (t < 0.71)
    return add(p, {"Head": (0.05 * w, 0.06 * w, 0), "Tail": (0.12 * w, 0, 0), "CrownF": (0.10 * w, 0, 0.12 * w)}), r


TRI_CLIPS = clipset("TrilobiteClips", (tri_swim, tri_chase, tri_idle, tri_sleep, tri_attack, tri_wake), (1.8, 0.6, 3.6, 4.2))


# ================================================================ 5. PLESIOSAUR
NECK = ["Neck1", "Neck2", "Neck3", "Neck4", "Neck5", "Head"]


def plesiosaur():
    b = [
        solid("Body", None, (0, 18, 0), 20, (10, 26), (-9, 9)),
        solid("Back", "Body", (0, 26, 0), 13, (25.6, 29), (-7, 8)),
        solid("Belly", "Body", (0, 10, 0), 13, (8, 10.4), (-8, 8)),
        solid("Hips", "Body", (0, 18, 8), 15, (11, 24.6), (8.5, 16.5)),
        solid("Tail1", "Hips", (0, 18, 16), 9.6, (13, 22.4), (16, 24.5)),
        solid("Tail2", "Tail1", (0, 18, 24), 6, (15, 20.6), (24, 32)),
        shape("TailFin", "Tail2", (0, 18, 31), "side", 0, 1.8, [(30, 16.4), (30, 19.6), (35, 26), (41, 29.6), (43, 28.6), (40.4, 20), (41, 13), (38, 10.4), (34, 13)]),
    ]
    for k, (w, y0, y1) in enumerate(((11.4, 14, 24.6), (9.6, 15, 24), (8.4, 15.6, 23.6), (7.6, 16, 23.4), (7.2, 16.2, 23.2))):
        z1 = -8.4 - 8 * k
        b.append(solid(f"Neck{k + 1}", "Body" if k == 0 else f"Neck{k}", (0, (y0 + y1) / 2, z1 + 0.4), w, (y0, y1), (z1 - 8.8, z1 + 0.6)))
    b += [
        solid("Head", "Neck5", (0, 20, -48.4), 11, (16, 26), (-60, -48)),
        solid("Snout", "Head", (0, 19, -59.4), 8, (16.2, 22.4), (-68.4, -59.6)),
        solid("Jaw", "Head", (0, 16, -50), 8.6, (12.6, 15.8), (-67.6, -49.4)),
        shape("Crest", "Head", (0, 25, -55), "side", 0, 2.2, [(-59, 25), (-56, 29), (-52, 32.4), (-46, 33.6), (-41, 32.4), (-45, 29.6), (-46, 26.6), (-48, 25)]),
    ]
    b += shapes("TeethTop", "Head", (4, 16.4, -62), "side", 4.2, 1.2, [(-68.6, 17), (-68, 12.6), (-67, 12.6), (-66.2, 15.4), (-65.2, 15.4), (-64.4, 13), (-63.4, 13), (-62.6, 15.4), (-61.6, 15.4), (-60.8, 13.4), (-60, 13.4),
                                                                       (-59, 15.4), (-58, 15.4), (-57, 14), (-56, 15.6), (-55, 17)])
    b += shapes("TeethLow", "Jaw", (4.4, 15.4, -62), "side", 4.7, 1.2, [(-67.6, 14.6), (-67, 14.6), (-66.2, 18.6), (-65.2, 18.6), (-64.4, 15.8), (-63.4, 15.8), (-62.6, 18), (-61.6, 18), (-60.8, 15.8), (-60, 15.8), (-59, 17.6), (-58, 15.6), (-57, 14.6)])
    b += shapes("Brow", "Head", (5.4, 24, -50), "side", 6, 2.2, [(-60.4, 21.6), (-60.4, 24.2), (-54, 27), (-49.4, 27), (-49.4, 25), (-55, 24)])
    b += shapes("ForeA", "Body", (9.4, 13, -4), "top", 13, 2.6, [(9, -9), (15, -8.6), (20, -6), (20, 2.4), (15, 2), (9, 0.6)])
    b += shapes("ForeB", "ForeA*", (19.6, 13, -2), "top", 13, 2, [(19, -6.4), (26, -3), (32, 3), (35, 8.6), (33, 9.6), (27, 6.6), (19, 2.6)])
    b += shapes("HindA", "Hips", (7, 14, 11), "top", 14, 2.4, [(6.6, 8.4), (12, 9), (16, 11), (16, 18), (12, 17.4), (6.6, 15.4)])
    b += shapes("HindB", "HindA*", (15.6, 14, 14), "top", 14, 1.8, [(15, 10.6), (21, 14), (26, 19.4), (28, 24), (26, 24.6), (21, 21), (15, 18.2)])
    return b


def plesio_skin(c, name, P):
    top, back, belly, mark = P["top"], P["back"], P["belly"], P["mark"]
    if name[:5] == "Teeth":
        allbright(c, IVORY)
        return
    if name == "Crest":
        fin_skin(c, name, P["fin"], P["fin2"], P["fin3"], root="d", every=3)
        return
    if name == "TailFin":
        fin_skin(c, name, P["fin"], P["fin2"], P["fin3"], root="f", every=3, rows=True)
        return
    if name[:4] in ("Fore", "Hind"):
        web = top if c.face == "top" else mix(belly, top, 0.25)
        for j in range(c.h):
            for i in range(c.w):
                x, y, z = c.at(i, j)
                q = cloud(abs(x), z, 14, 2.8)
                c.put(i, j, mark if q > 0.66 and c.face == "top" else web)
                if name[4] == "B" and abs(x) > (28 if name[0] == "F" else 22.4):
                    c.put(i, j, P["fin"])
        for j in range(c.h):
            for i in range(c.w):
                if c.on(i, j) and not c.on(i, j + 1):
                    c.put(i, j, P["fin2"] if name[4] == "B" else back)
                elif c.on(i, j) and not c.on(i, j - 1):
                    c.put(i, j, back)
        return
    if name[:4] == "Brow":
        c.fill(back)
        c.row(0, mix(back, top, 0.6))
        return
    neck = name[:4] == "Neck"
    seam = 14.6 if name in ("Body", "Hips", "Tail1", "Tail2", "Back", "Belly") else 18.2 if neck else 18
    hide(c, P, seam, 3, 1.5, 2.4)
    if name in ("Body", "Back", "Hips", "Tail1", "Tail2") or neck:
        def saddle(x, y, z):  # pale lagoon blotches over the back, ringed like an old map
            if c.face in ("bottom", "front", "back") or y < seam + 2:
                return None
            u, v = z, (y if c.face != "top" else 26 + 0.7 * (10 - abs(x)))
            q = cloud(u, v, 31, 3.3)
            return mark if q > 0.70 else back if q > 0.61 else None
        c.each(saddle)
    if name == "Head":
        if c.side:
            c.rect(0, -1, c.w - 1, 1, P["gum"])
            c.rect(c.w - 2, -2, 2, 1, P["gum"])
        elif c.face == "bottom":
            c.fill(P["mouth"])
    if name == "Snout":
        if c.face == "bottom":
            c.fill(P["mouth"])
        elif c.face != "top":
            c.row(-1, P["gum"])
        if c.face == "front":
            c.rect(1, 1, 1, 1, back)
            c.rect(c.w - 2, 1, 1, 1, back)
            for i in range(1, c.w, 2):
                c.put(i, -1, IVORY, True)
    if name == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 1, 5, 3, c.h - 6, P["tongue"])
        elif c.face != "bottom":
            c.row(0, P["gum"])


PLE = dict(top=(28, 122, 148), back=(14, 66, 100), belly=(255, 226, 140), mark=(96, 214, 202), fin=(255, 142, 58), fin2=(212, 84, 44), fin3=(150, 44, 44), gum=(206, 72, 84), mouth=(132, 22, 48),
           tongue=(244, 120, 130), lid=(20, 92, 122))
SWAN = [(0, 0.62), (0, 0.98), (0, 0.92), (0, 0.52), (0, 0.10), (0, -0.08)]


def neck(dirs, *waves):
    """the neck, as the way each piece points; waves = (yaw amp, pitch amp, phase fn of the piece)"""
    return aim(NECK, dirs)


def bent(base, t, yaw=0.0, pitch=0.0, n=1, lag=0.7, ph=0.0):
    out = []
    for k, d in enumerate(base):
        g = (k + 1) / len(base)
        out.append((d[0] + yaw * g * s(n * t, ph - lag * k), d[1] + pitch * g * s(n * t, ph + 1.3 - lag * k)))
    return out


def fly(t, amp, n=1, ph=0.0, sweep=0.0, lag=1.0):
    """underwater flight: the front paddles beat, the back ones answer half a stroke later, the tips lag"""
    out = {}
    for nm, off, g in (("Fore", 0.0, 1.0), ("Hind", 2.4, 0.85)):
        a = g * amp * s(n * t, ph + off)
        e = g * amp * 0.75 * s(n * t, ph + off - lag)
        tw = g * amp * 0.55 * s(n * t, ph + off + 1.5)
        out.update({nm + "AR": (tw, sweep, a), nm + "AL": (tw, -sweep, -a), nm + "BR": (0, sweep * 0.6, e), nm + "BL": (0, -sweep * 0.6, -e)})
    return out


def ple_swim(t):
    p = add(neck(bent(SWAN, t, 0.24, 0.10)), fly(t, 0.55), swish(t, ["Hips", "Tail1", "Tail2", "TailFin"], 0.26, lag=0.7, ph=0.5), {"Jaw": (-0.05 - 0.05 * s(t), 0, 0), "Crest": (0.05 * s(t, -1), 0, 0)},
            lr("Brow", x=0.05 * s(t, 1.0)))
    return p, (0, 1.05 + 0.34 * s(t, -1.6), 0.14 * s(t, 0.4), 0.05 * s(t, 0.6), 0.04 * s(t, 1), 0.05 * s(t, 2))


def ple_chase(t):
    """the neck comes down like a spear and jabs with every stroke"""
    g = pulse(t, 2, 0.6, 1.6)
    low = [(0, 0.34), (0, 0.42), (0, 0.24), (0, 0.02), (0, -0.10), (0, -0.04)]
    back_ = [(0, 0.62), (0, 0.84), (0, 0.62), (0, 0.10), (0, -0.20), (0, 0.10)]
    d = [(a[0], a[1] + (b[1] - a[1]) * (1 - g)) for a, b in zip(low, back_)]
    p = add(neck(bent(d, t, 0.20, 0.05, 1, 0.8)), fly(t, 0.85, 1, 0, 0.12), swish(t, ["Hips", "Tail1", "Tail2", "TailFin"], 0.45, lag=0.8), {"Jaw": (-0.12 - 0.45 * g, 0, 0), "Head": (0.16 * g, 0, 0)}, lr("Brow", x=-0.12))
    return p, (0.10 * s(t, 1), 1.9 + 0.45 * s(t, -1.6), 0.4 * s(2 * t, 0.4), -0.05 + 0.09 * s(t, 0.6), 0.06 * s(t, 1), 0.12 * s(t, 2))


def ple_idle(t):
    look = [(0.10 * s(t), 0.70), (0.24 * s(t), 1.05), (0.42 * s(t), 0.98), (0.58 * s(t), 0.55), (0.72 * s(t), 0.10), (0.85 * s(t), -0.14 + 0.08 * s(2 * t))]
    p = add(neck(look), fly(t, 0.22, 2), swish(t, ["Hips", "Tail1", "Tail2", "TailFin"], 0.18, lag=0.8), {"Jaw": (-0.06 - 0.08 * pulse(t, 2, 1.0, 3), 0, 0)}, lr("Brow", x=0.10 * s(2 * t, 1)))
    return p, (0, 0.35 + 0.14 * s(t, -1), 0, 0.02 * s(t), 0.03 * s(t), 0.02 * s(t, 1))


PLE_BED = -2.0


def ple_sleep(t):
    """swan style: the neck folds back along its side and the chin rests on a paddle"""
    b = s(t)
    d = [(0.62, -0.06 + 0.03 * b), (1.35, -0.12), (2.05, -0.16), (2.65, -0.10), (3.02, -0.04), (3.22, 0.05 + 0.02 * b)]
    p = add(neck(d), both({"ForeAR": (0, 0.10, -0.08 + 0.02 * b), "ForeBR": (0, 0.1, 0.03), "HindAR": (0, 0.1, -0.10), "HindBR": (0, 0.1, 0.04)}),
            {"Hips": (0.05, -0.14, 0), "Tail1": (0.12, -0.28, 0), "Tail2": (0.08, -0.36, 0), "TailFin": (0, -0.3 + 0.05 * s(t, -1.2), 0), "Jaw": (-0.03 - 0.04 * b, 0, 0), "ForeAL": (0, -0.35, 0.02)}, lr("Brow", x=0.08))
    return p, (0, PLE_BED + 0.07 * b, 0, 0, 0, 0.02 * b)


def ple_wake(t):
    a, z = ple_sleep(0), ple_idle(0)
    up1 = (add(neck([(0.5, 0.7), (0.8, 1.1), (0.9, 1.2), (0.8, 0.9), (0.6, 0.4), (0.4, 0.2)]), both({"ForeAR": (0, 0, 0.6), "ForeBR": (0, 0, 0.4), "HindAR": (0, 0, 0.4)}), lr("Brow", x=0.3)), (0, 0.6, 0.5, 0.10, 0, 0))
    coil_ = (add(neck([(0, 0.9), (0, 1.6), (0, 1.75), (0, 1.0), (0, 0.1), (0, -0.4)]), both({"ForeAR": (0, 0.1, -0.35), "ForeBR": (0, 0, -0.3), "HindAR": (0, 0, -0.3)}), lr("Brow", x=-0.1)), (0, 0.6, 0.9, 0.06, 0, 0))
    roar = (add(neck([(0, 0.5), (0, 0.72), (0, 0.55), (0, 0.22), (0, 0.10), (0, 0.32)]), both({"ForeAR": (0, -0.1, 0.55), "ForeBR": (0, 0, 0.35), "HindAR": (0, 0, 0.4), "HindBR": (0, 0, 0.3)}),
                {"Jaw": (-0.85, 0, 0), "Crest": (0.2, 0, 0)}, lr("Brow", x=-0.16)), (0, 1.3, -0.9, 0.10, 0, 0))
    p, r = keys(t, (0, a), (0.20, up1, ease_out), (0.40, coil_), (0.54, roar, back_out), (0.82, roar), (1, z))
    w, w2 = shiver(t, 0.48, 0.95, 7), shiver(t, 0.52, 0.97, 7)
    return add(p, {"Neck3": (0, 0.05 * w, 0), "Neck5": (0, 0.10 * w, 0), "Head": (0, 0.16 * w2, 0.08 * w2), "Jaw": (0.06 * w, 0, 0), "Tail1": (0, -0.12 * w, 0), "TailFin": (0, -0.3 * w2, 0)}), r


def ple_attack(t):
    rest = ple_swim(0)
    cock = (add(neck([(0, 1.0), (0, 1.75), (0, 2.0), (0, 1.25), (0, 0.15), (0, -0.25)]), both({"ForeAR": (0, -0.1, 0.55), "ForeBR": (0, 0, 0.4), "HindAR": (0, 0, 0.3)}), {"Jaw": (-0.35, 0, 0)}, lr("Brow", x=-0.16)),
            (0, 1.0, 1.7, 0.10, 0, 0))
    snap_ = (add(neck([(0, 0.40), (0, 0.42), (0, 0.10), (0, -0.14), (0, -0.16), (0, 0.10)]), both({"ForeAR": (0, 0.35, -0.5), "ForeBR": (0, 0.2, -0.3), "HindAR": (0, 0.2, -0.4)}), {"Jaw": (-0.95, 0, 0)}, lr("Brow", x=-0.16)),
             (0, 0.7, -2.0, -0.02, 0, 0))
    bite = (add(neck([(0, 0.26), (0, 0.20), (0, -0.06), (0, -0.22), (0, -0.24), (0, -0.30)]), both({"ForeAR": (0, 0.35, -0.4), "ForeBR": (0, 0.2, -0.2), "HindAR": (0, 0.2, -0.4)}), {"Jaw": (0.02, 0, 0)}, lr("Brow", x=-0.18)),
            (0, 0.6, -2.7, -0.05, 0, 0))
    p, r = keys(t, (0, rest), (0.30, cock, ease_out), (0.37, cock), (0.46, snap_, ease_in), (0.5, bite, ease_in), (0.78, bite), (1, rest))
    k = (1 - smooth((t - 0.5) / 0.38)) if t > 0.5 else 0.0  # whips its catch from side to side: a wave runs up the neck
    w = [k * math.sin((t - 0.5) * TAU * 4.5 - 0.5 * q) for q in range(6)]
    return add(p, {f"Neck{q + 1}": (0, 0.05 * (q + 1) * w[q], 0) for q in range(5)}, {"Head": (0, 0.30 * w[5], 0.2 * w[5]), "Tail1": (0, -0.2 * w[0], 0), "TailFin": (0, -0.3 * w[1], 0)}), r


PLE_CLIPS = clipset("PlesiosaurClips", (ple_swim, ple_chase, ple_idle, ple_sleep, ple_attack, ple_wake), (2.2, 0.84, 4.4, 4.6))


# ================================================================ 6. WALRUS WARLORD
def tusk(chipped=False):
    """a long ivory pick, curving back a little; the left one lost its point in some old battle"""
    pts = [(-35.6, 27), (-35.8, 16), (-35, 8), (-33, 3), (-30.6, 0.2), (-29.8, 0.4), (-30.4, 6), (-30.8, 12), (-30.6, 27)]
    if chipped:
        pts = [(-35.6, 27), (-35.8, 16), (-35, 9.6), (-33.6, 11), (-32.2, 7.4), (-31.2, 9), (-30.7, 13), (-30.6, 27)]
    return pts


def walrus():
    b = [
        solid("Body", None, (0, 13, 0), 23, (2.6, 26), (-6, 11)),
        solid("Chest", "Body", (0, 13, -5), 25, (4, 30), (-17.6, -5)),
        solid("Collar", "Chest", (0, 27, -10), 28, (24, 32), (-20, -2.6)),
        shape("CollarF", "Collar", (0, 25, -20), "front", -20.4, 1.8, [(-14, 27.6), (14, 27.6), (14, 19), (12, 22), (10, 17), (8, 21), (5.4, 14.6), (3, 19), (0, 11.6), (-3, 19), (-5.4, 14.6), (-8, 21), (-10, 17), (-12, 22), (-14, 19)]),
        solid("Head", "Chest", (0, 28, -14), 18, (25, 41), (-29, -13)),
        solid("Nose", "Head", (0, 33, -30), 6.4, (31.4, 35), (-37, -30)),
        solid("Jaw", "Head", (0, 25.6, -20), 11, (21, 25.4), (-33, -19)),
        solid("Helm", "Head", (0, 40, -21), 19.6, (39, 44.6), (-30.4, -12)),
        solid("HelmTop", "Helm", (0, 44, -21), 13, (44.4, 48), (-27, -15)),
        shape("Guard", "Helm", (0, 41, -30), "front", -30.8, 1.8, [(-2, 44.6), (2, 44.6), (2, 38), (1, 35), (-1, 35), (-2, 38)]),
        solid("Rump", "Body", (0, 12, 10), 17, (3, 20), (10.6, 20)),
        shape("TuskR", "Head", (5, 27, -32), "side", 5.4, 3.6, tusk()),
        shape("TuskL", "Head", (-5, 27, -32), "side", -5.4, 3.6, tusk(True)),
        solid("Spike", "HelmTop", (0, 48, -21), 3, (47.6, 51.4), (-22.5, -19.5)),
    ]
    b += solids("Muzzle", "Head", (4, 29, -28), (0.2, 9.4), (24.4, 33), (-36, -28.6))
    b += shapes("Stache", "Muzzle*", (1.4, 30, -36), "front", -37, 1.8, [(0.4, 32.4), (5, 32.6), (9, 30), (12, 27.8), (15, 28.4), (16.4, 31), (18.6, 31), (18, 27), (15, 23.6), (10, 23.4), (5, 26), (0.4, 27)])
    b += shapes("Horn", "Helm", (9, 42, -21), "front", -21, 3.8, [(9, 40), (9, 45), (13.6, 46.4), (16, 50), (16.4, 56), (18.4, 56), (20.6, 50), (19.4, 44), (15, 40.4)])
    b += shapes("Brow", "Head", (5, 38, -29), "front", -29.8, 1.6, [(2, 34.8), (2, 37), (5, 39.4), (9.6, 39.8), (9.6, 38), (6, 37)])
    b += solids("ArmA", "Chest", (11, 11, -11), (10, 17), (5, 14.6), (-15, -6))
    b += shapes("ArmB", "ArmA*", (14, 6, -9), "top", 4.6, 3, [(12, -14), (17, -17.6), (22, -18.6), (22, -17), (25, -16), (24.4, -14), (26.6, -12), (25, -9.6), (26, -7), (20, -4), (12, -5)])
    b += shapes("Hind", "Rump", (5, 7, 19), "top", 6, 2.6, [(1.4, 18.6), (8, 18.6), (12, 25), (14, 32), (11.6, 31), (10.6, 33.6), (8, 30.6), (6, 32), (4.4, 27), (1.4, 25)])
    return b


def walrus_skin(c, name, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if name[:4] == "Tusk":
        for j in range(c.h):
            for i in range(c.w):
                x, y, z = c.at(i, j)
                col = IVORY if i < c.w * 0.62 or y < 3 else P["ivory2"]
                if 17.6 < y < 21.6:
                    col = P["gold"] if y > 18.6 else P["gold2"]
                elif y > 23.4:
                    col = P["ivory2"]
                c.put(i, j, col, True)
        if name == "TuskL":
            seam_line(c, [(1, 13), (3, 15), (2, 17)], P["gold2"])
        return
    if name in ("Collar", "CollarF"):
        fur_skin(c, P["fur"], P["fur2"], P["fur3"], 3, 7)
        return
    if name[:6] == "Stache" or name[:4] == "Brow":
        fur_skin(c, P["hair"], P["hair2"], P["hair2"], 5, 5)
        return
    if name in ("Helm", "HelmTop", "Guard", "Spike"):
        c.fill(P["iron"])
        if name == "Helm":
            c.each(lambda x, y, z: P["gold"] if y < 41.4 else None)
            if c.face == "top":
                c.fill(P["iron"])
            else:
                for i in range(2, c.w, 4):
                    c.put(i, -2, P["gold2"])
                if c.side:
                    seam_line(c, [(8, 0), (9, 1), (8, 3)], P["dent"])
        if name == "HelmTop" and c.face != "bottom":
            m = c.w // 2
            c.rect(m - 1, 0, 2 + c.w % 2, c.h, P["gold"])
            c.rect(0, 0, 1, c.h, P["dent"])
        if name == "Guard":
            rimmed(c, P["gold"])
        if name == "Spike":
            c.fill(P["gold"])
        return
    if name[:4] == "Horn":
        for j in range(c.h):
            for i in range(c.w):
                x, y, z = c.at(i, j)
                q = abs(x) + 1.1 * (y - 40)
                col = P["ice"][0] if y > 52 else P["ice"][2] if y > 49 else mix(P["horn"], P["horn2"], (math.floor(q) % 4 == 0) * 0.7)
                c.put(i, j, col, y > 49)
        return
    if name == "Nose":
        c.fill(P["nose"])
        if c.face == "front":
            c.rect(1, 1, 1, 1, (30, 12, 20))
            c.rect(c.w - 2, 1, 1, 1, (30, 12, 20))
        return
    if name[:6] == "Muzzle":
        c.fill(P["muzzle"])
        c.each(lambda x, y, z: P["pore"] if (math.floor(abs(x)) % 3 == 1 and math.floor(y) % 3 == 0) else None)
        if c.face == "bottom":
            c.fill(P["pore"])
        return
    if name == "Jaw":
        c.fill(P["muzzle"])
        if c.face == "top":
            c.fill(P["mouth"])
        return
    if name[:4] == "ArmB" or name[:4] == "Hind":
        c.fill(back if c.face == "top" else mix(back, top, 0.5))
        for j in range(c.h):
            for i in range(c.w):
                x, y, z = c.at(i, j)
                if name[:4] == "ArmB" and z < -14.4 and c.on(i, j) and not (c.on(i, j - 1)):
                    c.put(i, j, P["ivory2"], True)
        c.each(lambda x, y, z: mul(back, 0.82) if (math.floor(abs(x) * 0.9 + z * 0.3)) % 4 == 0 else None)
        return
    seam = {"Body": 9.5, "Chest": 13, "Rump": 7, "Head": 27}.get(name, 4)
    hide(c, P, seam, 8, 1.6, 3.4)

    def folds(x, y, z):  # heavy skin folds across the back, and a few old scratches
        if c.face in ("front", "bottom") or y < seam + 1.4:
            return None
        k = (z + 1.6 * cloud(y if c.side else x, 0, 5, 5)) % 5.4
        return P["fold"] if k < 1.0 else None
    if name in ("Body", "Chest", "Rump"):
        c.each(folds)
    if name == "Head" and (c.face == "left" or c.face == "front"):  # the scar runs right through one eyebrow and cheek
        pts = [(8, 1), (7, 3), (7, 9), (5, 13)] if c.face == "left" else [(1, 9), (3, 12), (4, 15)]
        seam_line(c, pts, P["scar"], True)
        if c.face == "left":
            for a in ((6, 4), (8, 7), (5, 10), (7, 11)):
                c.put(a[0], a[1], P["scar"], True)
    if name in ("Body",) and c.side:
        for k in range(3):
            seam_line(c, [(4 + 3 * k, 5), (6 + 3 * k, 9)], P["scar"])


WAL = dict(top=(176, 92, 68), back=(122, 54, 54), belly=(232, 160, 124), fold=(140, 66, 58), scar=(255, 186, 166), muzzle=(248, 188, 158), pore=(170, 92, 84), nose=(76, 34, 46), mouth=(124, 18, 40),
           ivory2=(222, 192, 142), gold=(255, 190, 54), gold2=(190, 112, 26), iron=(104, 122, 154), dent=(62, 74, 104), horn=(236, 214, 176), horn2=(150, 110, 84), ice=ICE,
           fur=(226, 236, 250), fur2=(168, 190, 226), fur3=(112, 136, 190), hair=(255, 248, 232), hair2=(214, 188, 160), lid=(140, 66, 58))
WAL_REST = both({"ArmAR": (0, 0.05, -0.02)})


def wal_arms(fwd=0.0, out=0.0, lift=0.0, bend_=0.0, off=0.0):
    """front flippers: fwd = reach forward, out = spread, lift = off the floor; off = difference between the sides"""
    return {"ArmAR": (lift + off, -fwd, out), "ArmAL": (lift - off, fwd, -out), "ArmBR": (-lift + bend_ - off, 0, -0.6 * out), "ArmBL": (-lift + bend_ + off, 0, 0.6 * out)}


def wal_swim(t):
    """waddles: the weight rolls from flipper to flipper, the moustache and the fur swing after it"""
    p = add(wal_arms(0.30 * 0, 0.04, 0.0), {
        "ArmAR": (0.38 * s(t), 0.35 * s(t, 1.2), 0.10 * pulse(t, 1, 0, 1)), "ArmAL": (0.38 * s(t, math.pi), -0.35 * s(t, 1.2 + math.pi), -0.10 * pulse(t, 1, math.pi, 1)),
        "ArmBR": (-0.36 * s(t, -0.4), 0, 0), "ArmBL": (-0.36 * s(t, math.pi - 0.4), 0, 0),
        "Chest": (0.05 * s(2 * t, 0.4), 0.05 * s(t, 0.3), 0), "Head": (0.05 + 0.05 * s(2 * t, -0.4), 0.07 * s(t, 0.8), -0.07 * s(t, 0.2)), "Collar": (0.04 * s(2 * t, -0.8), 0, 0.03 * s(t, -0.6)), "CollarF": (0.10 * s(2 * t, -1.2), 0, 0),
        "Rump": (-0.10 * s(2 * t, -0.8), 0.10 * s(t, -1.0), 0), "HindL": (0.16 * s(2 * t, -1.6), 0.1 * s(t), 0), "HindR": (0.16 * s(2 * t, -1.6), 0.1 * s(t), 0), "Jaw": (-0.05 - 0.05 * s(2 * t), 0, 0)},
        lr("Stache", z=0.12 * s(2 * t, -1.0)), lr("Muzzle", z=0.03 * s(2 * t, -0.6)))
    return p, (0.22 * s(t, 0.1), 0.42 + 0.16 * s(2 * t, 0.8), 0.10 * s(2 * t), 0.04 * s(2 * t, 1.8), 0.05 * s(t, 0.6), 0.09 * s(t))


def wal_chase(t):
    """gallops like an angry sofa: hauls itself up on both flippers, throws its bulk forward, lands, and again"""
    up_, fall = s(t), s(t, -1.1)
    p = add(wal_arms(0.45 * s(t, 1.9), 0.16 + 0.16 * up_, 0.50 * s(t, 0.9), 0.35 * s(t, -0.3)), {
        "Chest": (0.16 * s(t, 0.2), 0, 0), "Head": (0.10 + 0.20 * s(t, -0.5), 0.05 * s(t), 0), "Collar": (0.10 * s(t, -1.0), 0, 0), "CollarF": (0.30 * s(t, -1.5), 0, 0),
        "Rump": (-0.26 * s(t, -0.6), 0, 0), "HindL": (0.42 * s(t, -1.4), 0, 0), "HindR": (0.42 * s(t, -1.4), 0, 0), "Jaw": (-0.30 - 0.18 * s(t, -0.8), 0, 0)},
        lr("Stache", z=0.34 * s(t, -1.6)), lr("Muzzle", z=0.08 * s(t, -1.2)), lr("Brow", z=0.15))
    return p, (0, 1.75 + 0.85 * up_, 0.35 * fall, 0.17 * s(t, 1.1), 0, 0.05 * s(2 * t))


def wal_idle(t):
    k = pulse(t, 1, 0.9, 4)  # twirls... well, wiggles its moustache and snorts
    p = add(wal_arms(0.05, 0.05), {"Chest": (0.05 + 0.03 * s(t), 0, 0), "Head": (0.05 + 0.03 * s(t, -0.5) + 0.06 * k, 0.24 * s(t, 0.5), 0.05 * s(t, 1)), "Collar": (0.03 * s(t, -0.6), 0, 0), "CollarF": (0.06 * s(t, -1), 0, 0),
                                  "Rump": (-0.03 * s(t, -0.7), 0.06 * s(t), 0), "HindR": (0.10 * max(0, s(2 * t)), 0, 0), "HindL": (0.10 * max(0, s(2 * t, math.pi)), 0, 0), "Jaw": (-0.06 - 0.08 * k, 0, 0)},
            lr("Stache", z=0.07 * s(t, -1) + 0.32 * k * s(6 * t)), lr("Muzzle", z=0.10 * k * s(6 * t, 0.8)), lr("Brow", z=-0.10 * k))
    return p, (0, 0.05 + 0.05 * s(t), 0, 0.02 * s(t), 0, 0.015 * s(t, 1))


def wal_sleep(t):
    """a snoring heap: chin down on its tusks, the moustache flutters with every breath out"""
    b, f = s(t), pulse(t, 1, 2.6, 2)
    p = add(wal_arms(-0.20, 0.10, 0.04 * b), {"Chest": (-0.10 + 0.05 * b, 0, 0), "Head": (0.27 - 0.03 * b, 0.05, 0.08), "Collar": (0.04 + 0.03 * b, 0, 0), "CollarF": (0.16, 0, 0),
                                                  "Rump": (0.04 - 0.02 * b, 0.10, 0), "HindR": (-0.05, 0.1, 0), "HindL": (-0.05, 0.1, 0), "Jaw": (-0.04 - 0.10 * f, 0, 0), "Helm": (-0.07, 0, -0.14)},
            lr("Stache", z=-0.12 + 0.20 * f + 0.07 * f * s(8 * t)), lr("Muzzle", z=0.05 * f), lr("Brow", z=-0.06))
    return p, (0, -0.50 + 0.09 * b, 0, 0.0, 0, 0.03)


def wal_wake(t):
    a, z = wal_sleep(0), wal_idle(0)
    snort = (add(wal_arms(0.1, 0.5, 0.2), {"Chest": (0.22, 0, 0), "Head": (0.20, 0, 0), "Helm": (0.2, 0, 0.25), "Jaw": (-0.1, 0, 0), "CollarF": (0.6, 0, 0)}, lr("Stache", z=0.6), lr("Brow", z=-0.35)), (0, 1.0, 0.5, 0.06, 0, 0))
    drop = (add(wal_arms(0.0, 0.1), {"Chest": (-0.12, 0, 0), "Head": (-0.10, 0, 0), "Helm": (-0.05, 0, 0)}, lr("Stache", z=-0.3), lr("Brow", z=0.18)), (0, -0.1, 0.5, -0.05, 0, 0))
    roar = (add(wal_arms(0.35, 0.75, 0.55, 0.3), {"Chest": (0.42, 0, 0), "Head": (0.34, 0, 0), "Jaw": (-0.80, 0, 0), "CollarF": (0.5, 0, 0), "Rump": (-0.25, 0, 0)}, lr("Stache", z=0.45), lr("Muzzle", z=0.10), lr("Brow", z=0.15)), (0, 0.9, 0.2, 0.20, 0, 0))
    stomp = (add(wal_arms(0.05, 0.1), {"Chest": (-0.10, 0, 0), "Head": (0.02, 0, 0), "CollarF": (0.1, 0, 0)}, lr("Stache", z=-0.25), lr("Brow", z=0.18)), (0, -0.12, -0.3, -0.03, 0, 0))
    p, r = keys(t, (0, a), (0.13, snort, back_out), (0.30, drop, ease_in), (0.48, roar, back_out), (0.76, roar), (0.85, stomp, ease_in), (0.90, stomp), (1, z))
    w = shiver(t, 0.40, 0.80, 8)
    return add(p, {"Head": (0, 0.10 * w, 0.05 * w), "Jaw": (0.07 * w, 0, 0), "CollarF": (0.10 * w, 0, 0)}, lr("Stache", z=0.25 * w), lr("Muzzle", z=0.06 * w)), r


def wal_attack(t):
    """rears up on its rump, then brings both tusks down like pickaxes, and yanks them out again"""
    rest = wal_swim(0)
    rear = (add(wal_arms(0.5, 0.8, 0.7, 0.3), {"Chest": (0.50, 0, 0), "Head": (0.42, 0, 0), "Jaw": (-0.45, 0, 0), "CollarF": (0.5, 0, 0), "Rump": (-0.45, 0, 0)}, lr("Stache", z=0.2), lr("Brow", z=0.18)), (0, 1.5, 1.6, 0.34, 0, 0))
    over = (add(wal_arms(0.6, 0.3, 0.3), {"Chest": (0.05, 0, 0), "Head": (0.10, 0, 0), "Jaw": (-0.30, 0, 0), "CollarF": (0.7, 0, 0), "Rump": (0.10, 0, 0)}, lr("Stache", z=0.5), lr("Brow", z=0.18)), (0, 1.5, -2.0, 0.05, 0, 0))
    slam = (add(wal_arms(0.1, 0.25), {"Chest": (-0.30, 0, 0), "Head": (-0.40, 0, 0), "Jaw": (0, 0, 0), "CollarF": (0, 0, 0), "Rump": (0.22, 0, 0), "HindL": (0.5, 0, 0), "HindR": (0.5, 0, 0)}, lr("Stache", z=-0.45), lr("Brow", z=0.2)), (0, 0.9, -3.0, -0.12, 0, 0))
    yank = (add(wal_arms(0.2, 0.3), {"Chest": (-0.05, 0, 0), "Head": (0.28, 0, 0), "Jaw": (-0.1, 0, 0), "CollarF": (0.2, 0, 0)}, lr("Stache", z=0.3), lr("Brow", z=0.18)), (0, 0.4, -2.2, 0.06, 0, 0))
    p, r = keys(t, (0, rest), (0.31, rear, ease_out), (0.37, rear), (0.45, over, ease_in), (0.5, slam, ease_in), (0.70, slam), (0.80, yank, back_out), (1, rest))
    w = settle(t, 0.5, 9, 0.08) * (1 - smooth((t - 0.8) / 0.2))
    return add(p, {"Chest": (0.05 * w, 0, 0), "Head": (0.04 * w, 0.05 * w, 0.05 * w), "Helm": (0.06 * w, 0, 0), "CollarF": (0.25 * w, 0, 0)}, lr("Stache", z=0.35 * w)), shift(r, 0, 0.10 * w, 0, 0, 0, 0.03 * w)


WAL_CLIPS = clipset("WalrusClips", (wal_swim, wal_chase, wal_idle, wal_sleep, wal_attack, wal_wake), (1.8, 0.74, 4.0, 4.4))


# ================================================================ whales: shared by the orca and the narwhal
def flukes(w, z0, z1):
    """a level whale tail: swept tips, a notch in the middle"""
    d = z1 - z0
    right = [(0, z0), (4, z0), (w * 0.45, z0 + d * 0.28), (w * 0.85, z0 + d * 0.62), (w, z0 + d * 0.98), (w * 0.94, z1), (w * 0.62, z0 + d * 0.80), (w * 0.3, z0 + d * 0.80), (w * 0.08, z0 + d * 0.98), (0, z0 + d * 0.78)]
    return right + [(-x, z) for x, z in right[::-1]]


def stroke(t, amp, chain=("Mid", "TailBase", "Fluke"), n=1, ph=0.0, lag=0.85, still=0.0):
    """whales swim up and down: the beat grows from the hips to the flukes"""
    out = {}
    for k, box in enumerate(chain):
        g = (0.45, 0.75, 1.15)[k]
        out[box] = (still + amp * g * s(n * t, ph - lag * (k + 1)), 0, 0)
    return out


# ================================================================ 7. FROST ORCA
def frost_orca():
    b = [
        solid("Body", None, (0, 18, 0), 19, (8, 27.6), (-10, 9)),
        solid("Back", "Body", (0, 27, 0), 12, (27, 30), (-9, 8.4)),
        solid("Head", "Body", (0, 18, -9), 17, (9.6, 26.4), (-25, -9.4)),
        solid("Snout", "Head", (0, 16, -24), 13, (12.4, 22), (-32, -24.4)),
        solid("Jaw", "Head", (0, 12, -11), 13, (7, 12), (-31, -10.4)),
        solid("Visor", "Head", (0, 26, -18), 13, (24.6, 29.4), (-27, -12)),
        shape("VisorTip", "Visor", (0, 26, -26), "side", 0, 7, [(-32.4, 21.4), (-30, 25), (-26, 28.4), (-22, 28.4), (-22, 23), (-27, 22)]),
        solid("Mid", "Body", (0, 18, 8), 14, (10, 25.4), (8.6, 21)),
        solid("TailBase", "Mid", (0, 18, 20), 8, (13.4, 22), (20.6, 32)),
        shape("Fluke", "TailBase", (0, 17.6, 31), "top", 17.6, 2.4, flukes(18, 30, 43)),
        shape("Blade", "Back", (0, 29, 0), "side", 0, 3.2, [(-6, 28), (-3, 38), (-0.6, 40), (2, 52), (5, 57), (6.4, 57), (6, 46), (8.6, 44), (8, 36), (11, 34), (10, 28)]),
        shape("Vein", "Blade", (0, 29, 0), "side", 0, 3.9, [(-1, 29), (0.6, 37), (2.4, 37.6), (3.4, 47), (4.8, 52), (5, 46), (4.4, 36.4), (2.8, 35.4), (2, 29)], glow=(40, 190, 255), light=20),
        shape("ShardA", "Mid", (0, 24, 11), "side", 0, 4.4, [(9, 23), (10, 30), (13, 33), (14, 30), (17, 36), (18.6, 36), (18, 29), (20, 28), (19, 23)]),
        shape("ShardB", "TailBase", (0, 21, 24), "side", 0, 3, [(21, 20), (23, 26), (25, 27.4), (26, 24), (29, 28), (30, 27), (29, 20)]),
        shape("Icicles", "Jaw", (0, 8, -29), "front", -30.4, 2, [(-6.6, 11), (6.6, 11), (6.6, 6), (5.4, 3.6), (4, 7), (2.4, 1.4), (1, 1.4), (-0.4, 6.4), (-2, -0.6), (-3.4, 6), (-5, 3), (-6.6, 7)]),
    ]
    b += shapes("ToothT", "Head", (5.6, 13, -24), "side", 6.6, 1.4, [(-32.6, 14), (-32.6, 10.4), (-31.4, 9), (-30.4, 12), (-29.4, 12), (-28.4, 9.4), (-27.4, 12), (-26.4, 12), (-25.4, 9.6), (-24.4, 12), (-23.4, 12), (-22.4, 10), (-21, 12.4), (-20, 14)])
    b += shapes("Shoulder", "Body", (9, 22, -4), "side", 10.2, 2.4, [(-6, 22), (-7, 27), (-3.4, 26), (-1.6, 32.6), (1, 28), (5, 34.6), (6, 28), (10.4, 29), (9, 23), (5, 20.4), (-1, 20)])
    b += shapes("Flip", "Body", (9, 12, -4), "top", 12, 2.2, [(8.6, -8), (16, -8), (23, -3), (26, 4), (24, 9), (19, 9), (13, 4), (8.6, 2)])
    b += shapes("Tusk", "Visor", (5.4, 27, -14), "side", 6.4, 2.2, [(-24, 27), (-20, 30), (-14, 33), (-7, 37.4), (-6, 36.4), (-9, 31), (-13, 27)])
    return b


def frost_orca_skin(c, name, P):
    top, belly = P["top"], P["belly"]
    if name in ("Visor", "VisorTip", "Blade", "ShardA", "ShardB", "Icicles") or name[:8] == "Shoulder" or name[:4] == "Tusk":
        ice_skin(c, ICE, 0.6 if name not in ("Icicles",) else 0.2, name)
        if name == "Visor" and c.face == "bottom":
            c.fill(ICE[3])
        return
    if name[:5] == "Tooth":
        allbright(c, IVORY)
        c.row(0, P["gum"])
        return
    if name == "Fluke" or name[:4] == "Flip":
        c.fill(top if c.face == "top" else belly if name == "Fluke" else P["sheen"])
        rimmed(c, ICE[2])
        for j in range(c.h):
            for i in range(c.w):
                x, y, z = c.at(i, j)
                far = abs(x) > (14.4 if name == "Fluke" else 20)
                if far and c.on(i, j):
                    c.put(i, j, ICE[1] if (i + j) % 3 else ICE[0], True)
        return

    def coat(x, y, z):
        if c.face == "top":
            return P["sheen"] if abs(x) < 2 else top
        if c.face == "bottom":
            return belly
        if name == "Jaw":
            return belly
        if name in ("Body", "Mid"):  # the white belly climbs up the flank in one clean wave
            e = 12.4 + 5.2 * math.exp(-((z - 8) / 5.0) ** 2)
        elif name == "TailBase":
            e = 14
        else:
            e = 13.6
        if name == "Body" and 21.5 < y < 25.4 and z > 2.5 + (25 - y):
            return P["saddle"]
        if name == "Mid" and 20.5 < y < 24.4 and z < 15 - (y - 20) * 0.5:
            return P["saddle"]
        return belly if y < e else P["sheen"] if y < e + 1 else top
    c.each(coat)
    if name == "Head" and c.side:  # the eye patch, with the real eye glaring out below its front corner
        for j, (a, b_) in enumerate(((9, 13), (7, 15), (7, 16), (7, 16), (8, 16), (9, 15))):
            c.rect(a, 2 + j, b_ - a, 1, belly)
        c.rect(0, -1, c.w - 2, 1, P["gum"])
    if name == "Head" and c.face == "bottom":
        c.fill(P["mouth"])
    if name == "Snout":
        if c.face == "bottom":
            c.fill(P["mouth"])
        elif c.face != "top":
            c.row(-1, P["gum"])
        if c.face == "front":
            for i in range(1, c.w - 1, 2):
                c.put(i, -1, IVORY, True)
    if name == "Jaw":
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 2, 5, 5, c.h - 6, P["tongue"])
        elif c.face != "bottom":
            c.row(0, P["gum"])
            for i in range(1, c.w - (4 if c.side else 1), 2):
                c.put(i, 0, IVORY, True)


ORC = dict(top=(30, 34, 58), sheen=(58, 68, 108), belly=(246, 250, 255), saddle=(150, 176, 214), gum=(220, 62, 92), mouth=(130, 18, 52), tongue=(248, 128, 148), lid=(30, 34, 58))


def orca_flip(t, amp, n=1, base=-0.12, sweep=0.0):
    return {"FlipR": (0.20 * amp * s(n * t, 1.4), sweep, base + 0.36 * amp * s(n * t)), "FlipL": (0.20 * amp * s(n * t, 1.4), -sweep, -base - 0.36 * amp * s(n * t))}


def orca_swim(t, amp=1.0, jaw=0.06):
    p = add(stroke(t, 0.34 * amp), orca_flip(t, amp), {"Head": (0.09 * amp * s(t, 0.4), 0.05 * amp * s(t, 1.0), 0), "Jaw": (-jaw - 0.05 * s(t, 1.0), 0, 0),
                                                       "Blade": (0, 0, 0.05 * amp * s(t, -0.6)), "Icicles": (0.12 * amp * s(t, -0.8), 0, 0)})
    return p, (0.08 * amp * s(t, 1.0), 0.20 + 0.30 * amp * s(t, 0.9), 0, 0.09 * amp * s(t, -0.3), 0.03 * amp * s(t), 0.06 * amp * s(t, 0.6))


def orca_chase(t):
    """porpoises after you: leaps, dives, jaws wide at the top of every arc"""
    g = pulse(t, 1, 1.0, 1.4)
    p = add(stroke(t, 0.62, n=2), orca_flip(t, 0.9, 2, -0.1, 0.35), {"Head": (0.05 + 0.24 * g, 0.05 * s(2 * t), 0), "Jaw": (-0.10 - 0.62 * g, 0, 0), "Blade": (0, 0, 0.08 * s(2 * t)), "Icicles": (0.4 * s(2 * t, -0.8), 0, 0)})
    return p, (0.10 * s(t), 0.95 + 0.85 * s(t, 0.5), 0.30 * s(t, 1.4), 0.20 * s(t, 2.0), 0.04 * s(t), 0.12 * s(t, 0.9))


def orca_idle(t):
    k = pulse(t, 1, -1.0, 4)
    p, r = orca_swim(t, 0.45, 0.08)
    p = add(p, {"Head": (0.05 * k, 0.17 * s(t, 0.2), 0.05 * s(t)), "Jaw": (-0.22 * k, 0, 0)})
    return p, shift(r, 0, 0, 0, 0, 0.05 * s(t, 0.6), 0.03 * s(t, 1))


def orca_sleep(t):
    b = s(t)
    p = {"Head": (-0.05 + 0.02 * b, 0.10, 0), "Jaw": (-0.02 - 0.05 * pulse(t, 1, 0, 1), 0, 0), "Mid": (0.05, 0.12, 0), "TailBase": (0.08, 0.20, 0), "Fluke": (0.02 + 0.03 * s(t, -1), 0.08, 0), "Icicles": (1.42 + 0.05 * b, 0, 0),
         "FlipR": (0, 0.2, -0.16 - 0.02 * b), "FlipL": (0, -0.2, 0.16 + 0.02 * b)}
    return p, (0, -1.95 + 0.08 * b, 0, 0.0, 0, 0.03)


def orca_wake(t):
    """spyhops: jolts, sinks, then stands straight up in the water to look at you, and roars"""
    a, z = orca_sleep(0), orca_idle(0)
    jolt = (add({"Head": (0.20, 0, 0), "Jaw": (-0.1, 0, 0), "Mid": (-0.2, 0, 0), "TailBase": (-0.3, 0, 0), "Fluke": (-0.4, 0, 0)}, lr("Flip", z=0.5)), (0, 0.8, 0.5, 0.10, 0, 0))
    dip = (add({"Head": (-0.14, 0, 0), "Mid": (0.2, 0, 0), "TailBase": (0.3, 0, 0), "Fluke": (0.5, 0, 0)}, lr("Flip", z=-0.2)), (0, -0.4, 0.8, -0.16, 0, 0))
    hop = (add({"Head": (-0.20, 0, 0), "Jaw": (-0.85, 0, 0), "Mid": (-0.25, 0, 0), "TailBase": (-0.35, 0, 0), "Fluke": (-0.5, 0, 0)}, lr("Flip", y=-0.2, z=0.55)), (0, 3.0, 0.9, 0.80, 0, 0))
    p, r = keys(t, (0, a), (0.13, jolt, ease_out), (0.30, dip), (0.50, hop, back_out), (0.80, hop), (1, z))
    w = shiver(t, 0.42, 0.92, 7)
    return add(p, {"Head": (0, 0.12 * w, 0.05 * w), "Jaw": (0.07 * w, 0, 0), "Icicles": (0.2 * w, 0, 0), "FlipR": (0, 0, 0.22 * w), "FlipL": (0, 0, 0.22 * w), "Fluke": (0, 0, 0.2 * w)}), shift(r, 0, 0, 0, 0, 0.04 * w, 0.05 * w)


def orca_attack(t):
    """breaches: up and over you, jaws first"""
    rest = orca_swim(0, 0.6)
    coil_ = (add({"Head": (0.18, 0, 0), "Jaw": (-0.35, 0, 0), "Mid": (0.24, 0, 0), "TailBase": (0.38, 0, 0), "Fluke": (0.5, 0, 0)}, lr("Flip", z=0.4)), (0, 0.3, 2.2, 0.18, 0, 0))
    leap = (add({"Head": (0.32, 0, 0), "Jaw": (-1.0, 0, 0), "Mid": (-0.24, 0, 0), "TailBase": (-0.38, 0, 0), "Fluke": (-0.6, 0, 0)}, lr("Flip", y=0.4, z=0.3)), (0, 3.4, -1.0, 0.10, 0, 0))
    crash = (add({"Head": (-0.16, 0, 0), "Jaw": (0.03, 0, 0), "Mid": (-0.30, 0, 0), "TailBase": (-0.36, 0, 0), "Fluke": (-0.5, 0, 0)}, lr("Flip", y=0.3, z=0.15)), (0, 0.7, -3.2, -0.42, 0, 0))
    slap = (add({"Head": (0.10, 0, 0), "Jaw": (0.0, 0, 0), "Mid": (0.16, 0, 0), "TailBase": (0.24, 0, 0), "Fluke": (0.45, 0, 0)}, lr("Flip", z=0.1)), (0, 0.1, -2.6, 0.04, 0, 0))
    p, r = keys(t, (0, rest), (0.28, coil_, ease_out), (0.42, leap, ease_out), (0.5, crash, ease_in), (0.62, crash), (0.72, slap, ease_in), (0.82, slap), (1, rest))
    w = settle(t, 0.5, 7, 0.14) * (1 - smooth((t - 0.8) / 0.2))
    return add(p, {"Head": (0, 0.26 * w, 0.14 * w), "Mid": (0, -0.14 * w, 0), "TailBase": (0, -0.16 * w, 0), "Fluke": (0, 0, 0.2 * w), "Icicles": (0.3 * w, 0, 0)}), r


ORC_CLIPS = clipset("FrostOrcaClips", (orca_swim, orca_chase, orca_idle, orca_sleep, orca_attack, orca_wake), (1.9, 0.9, 3.8, 4.4))


# ================================================================ 8. LEOPARD SEAL
def leopard_seal():
    b = [
        solid("Body", None, (0, 13, 0), 16, (5, 21), (-6, 8)),
        solid("Chest", "Body", (0, 14, -5), 17, (5.6, 22.6), (-16, -5.4)),
        solid("Neck1", "Chest", (0, 15, -15), 13, (9, 22), (-23, -15)),
        solid("Neck2", "Neck1", (0, 16, -22), 11.6, (10.6, 21.4), (-29.6, -22)),
        solid("Head", "Neck2", (0, 16, -29), 15, (11, 22), (-42, -28.6)),
        solid("Snout", "Head", (0, 16, -41), 12, (12, 19), (-51, -41.4)),
        solid("Nose", "Snout", (0, 18, -50), 6, (17, 20), (-52, -46)),
        solid("Jaw", "Head", (0, 11.6, -31), 13.4, (6.6, 11.4), (-50, -29.4)),
        solid("Mid", "Body", (0, 12, 7), 12.6, (5.4, 18), (7.6, 17)),
        solid("Tail1", "Mid", (0, 11, 16), 8.4, (6.4, 15), (16.6, 25)),
        shape("FangT", "Head", (0, 12, -49), "front", -50.4, 1.6, [(-6, 13), (6, 13), (6, 12), (5.5, 12), (5.5, 9), (5, 7), (4, 7), (3.5, 9), (3.5, 12), (2, 12), (2, 10), (1, 10), (1, 12), (-1, 12), (-1, 10), (-2, 10), (-2, 12), (-3.5, 12), (-3.5, 9), (-4, 7), (-5, 7), (-5.5, 9), (-5.5, 12), (-6, 12)]),
        shape("FangL", "Jaw", (0, 11, -48), "front", -49, 1.6, [(-6, 10.6), (6, 10.6), (6, 11.6), (3.5, 11.6), (3.5, 14), (3, 15.4), (2, 15.4), (1.5, 14), (1.5, 11.6), (-1.5, 11.6), (-1.5, 14), (-2, 15.4), (-3, 15.4), (-3.5, 14), (-3.5, 11.6), (-6, 11.6)]),
    ]
    # three-pointed teeth, all the way back to the cheeks
    comb = lambda z0, y, h, n, d: [(z0, y)] + [q for k in range(n) for q in ((z0 + d * k + 0.2, y - h * 0.55), (z0 + d * k + d * 0.45, y - h), (z0 + d * k + d * 0.8, y - h * 0.5))] + [(z0 + d * n, y)]
    b += shapes("TeethT", "Head", (6, 12, -40), "side", 6.4, 1.3, comb(-49.8, 13.4, 3.7, 5, 3.9))
    b += shapes("TeethL", "Jaw", (6, 11, -40), "side", 5.8, 1.3, [(z, 21.4 - y) for z, y in comb(-46.4, 11.4, 2.6, 4, 3.9)])
    b += shapes("Brow", "Head", (7, 20, -34), "side", 7.6, 2.4, [(-42.6, 18.6), (-42.6, 21), (-36, 23.4), (-30, 23.4), (-30, 21.6), (-36, 21)])
    b += shapes("Whisk", "Snout", (5.6, 14.6, -47), "front", -47, 1, [(5.6, 16.6), (12, 18), (12, 17), (6.6, 15.4), (13, 14.8), (13, 13.8), (5.6, 14), (11, 11.4), (10.4, 10.6), (5.6, 12.8)])
    b += shapes("FlipA", "Chest", (8, 9, -10), "top", 9, 3, [(7.6, -15), (13, -14), (18, -11), (18, -3.4), (13, -3), (7.6, -5)])
    b += shapes("FlipB", "FlipA*", (17.4, 9, -8), "top", 9, 2.2, [(17, -11.4), (24, -8), (29, -2), (31, 4), (28, 5), (22, 1), (17, -3)])
    b += shapes("Hind", "Tail1", (2.6, 11, 24), "top", 10.6, 2, [(0.4, 24), (5, 24), (9, 29), (11, 36), (9, 36.6), (7.4, 34), (6, 37), (4, 33), (2.4, 34), (0.4, 29)])
    return b


def leopard_skin(c, name, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if name[:4] == "Fang" or name[:5] == "Teeth":
        allbright(c, IVORY)
        up_ = name in ("FangL",) or name[:6] == "TeethL"
        c.row(-1 if up_ else 0, P["mouth"])
        return
    if name[:5] == "Whisk":
        c.fill(P["whisk"])
        return
    if name[:4] == "Brow":
        c.fill(back)
        c.row(0, top)
        return
    if name == "Nose":
        c.fill(P["nose"])
        if c.face == "front":
            c.put(1, 1, (0, 0, 0))
            c.put(c.w - 2, 1, (0, 0, 0))
        return

    def spot(x, y, z, light):
        """rosettes: dark on the silver, smoke rings on the dark back"""
        u, v = (z if c.face not in ("front", "back") else abs(x) + 60), (y if c.face not in ("top", "bottom") else abs(x) + 30)
        best = 9.0
        i, j = math.floor(u / 4.6), math.floor(v / 4.2)
        for a in range(i - 1, i + 2):
            for q in range(j - 1, j + 2):
                if h2("sp", a, q) < 0.70:
                    pu, pv = (a + 0.25 + 0.5 * h2("u", a, q)) * 4.6, (q + 0.25 + 0.5 * h2("v", a, q)) * 4.2
                    best = min(best, math.hypot(u - pu, v - pv) / (0.85 + 0.75 * h2("r", a, q)))
        return best < 1.0
    if name[:4] in ("Flip", "Hind"):
        c.fill(top if c.face == "top" else mix(top, belly, 0.4))
        c.each(lambda x, y, z: back if spot(x, y, z, 0) else None)
        rimmed(c, back)
        return
    seam = {"Body": 12.4, "Chest": 14, "Neck1": 15.4, "Neck2": 15.6, "Head": 16, "Snout": 15, "Mid": 11, "Tail1": 10}.get(name, 30)

    def coat(x, y, z):
        if c.face == "top":
            base, dark = (back if abs(x) < 2.6 + 1.6 * cloud(z, 1, 4) else top), False
        elif c.face == "bottom":
            base, dark = belly, True
        else:
            e = seam + 1.6 * (cloud(z if c.side else x, 2, 4, 3.4) - 0.5)
            base, dark = (top if y > e + 0.8 else P["mid"] if y > e - 0.8 else belly), y < e
        if name in ("Snout", "Jaw") or name == "Head" and y < 14:
            return base
        if spot(x, y, z, dark):
            return P["spot"] if dark else back if c.face != "top" or abs(x) > 3 else P["mid"]
        return base
    c.each(coat)
    if name in ("Head", "Snout"):
        if c.face == "bottom":
            c.fill(P["mouth"])
        elif c.side:
            c.row(-1, P["mouth"])
            c.row(-2, P["mouth"])
            c.row(-3, P["gum"])
            if name == "Head":  # the grin carries on up the cheek, right past the eye
                for k, (i, a) in enumerate(((-5, -4), (-4, -5), (-3, -6), (-2, -7))):
                    c.put(i, a, P["gum"], True)
                    for j in range(a + 1, a + 4):
                        c.put(i, j, P["mouth"])
                    for j in range(a + 4, 0):
                        c.put(i, j, belly)
                    if k % 2 == 0:
                        c.put(i, a + 1, IVORY, True)
                c.put(-1, -7, P["gum"], True)
        elif c.face == "front":
            c.row(-1, P["mouth"])
            c.row(-2, P["gum"])
    if name == "Jaw":
        c.fill(belly)
        c.each(lambda x, y, z: P["spot"] if c.face != "top" and y < 9.6 and spot(x, y, z, 1) else None)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 2, 4, 5, c.h - 6, P["tongue"])
        elif c.face != "bottom":
            c.row(0, P["mouth"])
            c.row(1, P["gum"])


SEAL = dict(top=(88, 104, 140), back=(44, 54, 88), mid=(148, 164, 190), belly=(238, 242, 248), spot=(92, 104, 138), nose=(28, 26, 44), gum=(232, 56, 92), mouth=(142, 16, 52), tongue=(255, 128, 150),
            whisk=(236, 240, 250), lid=(60, 72, 108))
SEAL_NECK = ["Chest", "Neck1", "Neck2", "Head"]


def seal_neck(*d):
    return aim(SEAL_NECK, d)


def seal_flip(t, amp, n=1, base=0.0, sweep=0.0, alt=0.0):
    out = {}
    for sd, sg, o in (("R", 1, 0.0), ("L", -1, alt)):
        out["FlipA" + sd] = (0.4 * amp * s(n * t, 1.3 + o), sg * sweep, sg * (base + amp * s(n * t, o)))
        out["FlipB" + sd] = (0, sg * sweep * 0.6, sg * (0.5 * base + 0.9 * amp * s(n * t, o - 1.0)))
    return out


def seal_tail(t, amp, n=1, ph=0.0, yaw=0.0):
    p = {}
    for k, b in enumerate(("Mid", "Tail1")):
        p[b] = (0.35 * amp * s(n * t, ph - 0.8 * k + 1.0), (0.7 + 0.4 * k) * amp * s(n * t, ph - 0.8 * (k + 1)) + yaw, 0)
    a = 1.4 * amp * s(n * t, ph - 2.6)
    p["HindR"], p["HindL"] = (0, a + 0.10, 0.2 * a), (0, a - 0.10, 0.2 * a)
    return p


def seal_swim(t, amp=1.0, jaw=0.10):
    """glides like a snake: one long wave from the grin to the hind flippers"""
    y = lambda k: 0.20 * amp * s(t, 0.7 - 0.7 * k)
    p = add(seal_neck((y(3) * 0.6, 0.12), (y(2), 0.46), (y(1) * 1.2, 0.46), (y(0) * 0.5, -0.02 + 0.03 * s(t))), seal_tail(t, 0.30 * amp, 1, 0.2), seal_flip(t, 0.34 * amp, 1, -0.05), {"Jaw": (-jaw - 0.04 * s(t, 1.0), 0, 0)},
            lr("Whisk", y=0.12 * s(2 * t)), lr("Brow", x=0.03 * s(t, 1)))
    return p, (0.16 * amp * s(t, 2.0), 0.85 + 0.18 * amp * s(2 * t), 0, 0.03 * s(t), 0.10 * amp * s(t, 3.4), 0.10 * amp * s(t, 0.4))


def seal_chase(t):
    g = pulse(t, 2, 0.3, 1.5)
    y = lambda k: 0.26 * s(t, 0.7 - 0.8 * k)
    p = add(seal_neck((y(3) * 0.6, 0.04), (y(2), 0.10 + 0.12 * (1 - g)), (y(1) * 1.2, 0.02), (y(0) * 0.4, 0.04 + 0.18 * g)), seal_tail(t, 0.46, 1, 0.2), seal_flip(t, 0.55, 2, 0.0, 0.40), {"Jaw": (-0.22 - 0.62 * g, 0, 0)},
            lr("Whisk", y=0.4 + 0.2 * s(2 * t)), lr("Brow", x=-0.10))
    return p, (0.22 * s(t, 2.0), 1.45 + 0.32 * s(2 * t), -0.30 * g, -0.02 + 0.06 * s(2 * t, 1), 0.14 * s(t, 3.4), 0.20 * s(t, 0.4))


def seal_idle(t):
    """the cobra: head held high and dead level while the neck sways under it, the grin slowly opening"""
    a = 0.34 * s(t)
    k = pulse(t, 1, -0.3, 3)
    p = add(seal_neck((0.3 * a, 0.52), (0.9 * a, 1.16), (0.5 * a - 0.10 * s(t, 0.8), 1.12), (-0.35 * a, -0.08 + 0.04 * s(2 * t))), seal_tail(t, 0.16, 1), seal_flip(t, 0.08, 2, -0.16), {"Jaw": (-0.08 - 0.26 * k, 0, 0)},
            lr("Whisk", y=0.25 * k * s(6 * t)), lr("Brow", x=0.06 * k))
    return p, (0.10 * s(t), 0.10 + 0.06 * s(2 * t), 0, 0.02 * s(2 * t), 0.02 * s(t), 0.03 * s(t))


def seal_sleep(t):
    b = s(t)
    p = add(seal_neck((0.12, -0.05 + 0.03 * b), (0.42, -0.10 + 0.02 * b), (0.78, -0.08), (1.02, 0.02)), {"Mid": (0.02, -0.22, 0), "Tail1": (0.06, -0.38, 0), "HindR": (0, -0.2, -0.05), "HindL": (0, -0.35, 0.05 + 0.04 * s(t, -1)),
                                                                                                    "Jaw": (-0.02 - 0.05 * pulse(t, 1, 0, 1), 0, 0)},
            both({"FlipAR": (0, 0.35, -0.10), "FlipBR": (0, 0.3, 0.05)}), lr("Whisk", z=-0.3), lr("Brow", x=0.08))
    return p, (0, -1.35 + 0.08 * b, 0, 0, 0, 0.02 + 0.015 * b)


def seal_wake(t):
    a, z = seal_sleep(0), seal_idle(0)
    jolt = (add(seal_neck((0.1, 0.35), (0.2, 0.75), (0.2, 0.8), (0.1, 0.3)), lr("FlipA", z=0.6), lr("FlipB", z=0.4), {"Jaw": (-0.05, 0, 0), "HindR": (0, 0.3, 0), "HindL": (0, -0.3, 0)}, lr("Brow", x=0.25)), (0, 0.9, 0.5, 0.08, 0, 0))
    sway = (add(seal_neck((0.15, 0.45), (0.45, 1.15), (0.40, 1.15), (-0.05, -0.10)), lr("FlipA", z=-0.1), {"Jaw": (-0.02, 0, 0)}, lr("Brow", x=-0.05)), (0, 0.1, 0.7, 0.04, 0, 0))
    hiss = (add(seal_neck((0, 0.32), (0, 0.62), (0, 0.42), (0, 0.16)), lr("FlipA", z=0.35), lr("FlipB", z=0.3), {"Jaw": (-1.20, 0, 0), "HindR": (0, 0.35, 0), "HindL": (0, -0.35, 0)}, lr("Whisk", y=-0.4), lr("Brow", x=-0.12)), (0, 0.6, -0.8, 0.10, 0, 0))
    p, r = keys(t, (0, a), (0.14, jolt, ease_out), (0.34, sway), (0.49, hiss, back_out), (0.82, hiss), (1, z))
    w = shiver(t, 0.44, 0.94, 9)
    return add(p, {"Neck2": (0, 0.05 * w, 0), "Head": (0, 0.09 * w, 0.05 * w), "Jaw": (0.06 * w, 0, 0), "Tail1": (0, 0.2 * w, 0), "HindR": (0, 0.3 * w, 0), "HindL": (0, 0.3 * w, 0)}, lr("Whisk", y=0.2 * w)), r


def seal_attack(t):
    """a strike like a viper's: neck folded right back, then the whole seal straightens out behind its teeth"""
    rest = seal_swim(0)
    cock = (add(seal_neck((0.30, 0.42), (0.60, 1.25), (0.10, 1.30), (-0.05, -0.14)), seal_flip(0, 0, 1, 0.45), {"Jaw": (-0.45, 0, 0), "Mid": (0, 0.35, 0), "Tail1": (0, 0.5, 0), "HindR": (0, 0.4, 0), "HindL": (0, 0.4, 0)}, lr("Brow", x=-0.12)), (0, 0.5, 2.2, 0.12, 0, 0))
    out = (add(seal_neck((0, 0.02), (0, -0.02), (0, 0.02), (0, 0.34)), seal_flip(0, 0, 1, -0.35, 0.6), {"Jaw": (-1.25, 0, 0), "Mid": (0, -0.1, 0), "Tail1": (0, -0.15, 0)}, lr("Whisk", y=0.6), lr("Brow", x=-0.12)), (0, 0.7, -2.8, 0.02, 0, 0))
    bite = (add(seal_neck((0, -0.06), (0, -0.12), (0, -0.14), (0, -0.18)), seal_flip(0, 0, 1, -0.25, 0.6), {"Jaw": (0.02, 0, 0)}, lr("Whisk", y=0.5), lr("Brow", x=-0.14)), (0, 0.6, -3.5, -0.04, 0, 0))
    p, r = keys(t, (0, rest), (0.32, cock, ease_out), (0.39, cock), (0.465, out, ease_in), (0.5, bite, ease_in), (0.80, bite), (1, rest))
    k = (1 - smooth((t - 0.5) / 0.38)) if t > 0.5 else 0.0  # leopard seals fling their catch about until it comes apart
    w = [k * math.sin((t - 0.5) * TAU * 5 - 0.6 * q) for q in range(5)]
    return add(p, {"Chest": (0, 0.08 * w[0], 0), "Neck1": (0, 0.22 * w[1], 0), "Neck2": (0, 0.26 * w[2], 0), "Head": (0, 0.30 * w[3], 0.35 * w[3]), "Mid": (0, -0.2 * w[1], 0), "Tail1": (0, -0.3 * w[2], 0)}), shift(r, 0, 0, 0, 0, 0, 0.12 * w[1])


SEAL_CLIPS = clipset("LeopardSealClips", (seal_swim, seal_chase, seal_idle, seal_sleep, seal_attack, seal_wake), (1.9, 0.7, 4.0, 4.4))


# ================================================================ 9. YETI CRAB
def tufts(x0, x1, y0, y1, step=3.0, deep=0.0, seed=0):
    """a hanging fringe: a straight top edge (y1) and ragged locks down to about y0"""
    pts, x, k = [(x0, y1), (x1, y1)], x1, 0
    while x > x0 + 0.1:
        n = max(x0, x - step)
        pts += [(x, y0 + 2.6 + 1.4 * h2("tf", seed, k)), ((x + n) / 2, y0 + 3.0 * h2("tl", seed, k)), (n + 0.4, y0 + 2.6 + 1.6 * h2("tg", seed, k))]
        x, k = n, k + 1
    return pts


def yeti_crab():
    b = [
        solid("Body", None, (0, 15, 0), 25, (9, 23), (-7, 11)),
        solid("Hump", "Body", (0, 23, 2), 20, (22.4, 27.6), (-6, 9)),
        solid("Tuft", "Hump", (0, 27, 1), 12, (27, 30.4), (-4, 6)),
        solid("Face", "Body", (0, 16, -7), 18, (10, 23.4), (-12, -6.4)),
        shape("Mane", "Body", (0, 23, -9), "front", -9.6, 3.4, [(-13, 14), (-11.6, 24), (-9, 28), (-5, 30.6), (-2.4, 29), (0, 33), (2.4, 29), (5, 30.6), (9, 28), (11.6, 24), (13, 14), (15.4, 17), (14.6, 21), (16, 25), (12.6, 27.6), (12, 31.4), (8, 31.6),
                                                                (5.4, 34.6), (2.6, 33), (0, 36), (-2.6, 33), (-5.4, 34.6), (-8, 31.6), (-12, 31.4), (-12.6, 27.6), (-16, 25), (-14.6, 21), (-15.4, 17)]),
        shape("Brow", "Face", (0, 22, -12), "front", -12.8, 2.2, [(-9.6, 25), (9.6, 25), (10.4, 21), (7, 21.6), (4.4, 19.6), (2.4, 18.4), (0, 20), (-2.4, 18.4), (-4.4, 19.6), (-7, 21.6), (-10.4, 21)]),
        solid("Nose", "Face", (0, 16, -12), 5, (14, 17.4), (-14, -11.6)),
        solid("Jaw", "Face", (0, 10.6, -8), 14, (6, 11), (-14, -6.6)),
        shape("Fangs", "Jaw", (0, 10, -14), "front", -14.4, 1.6, [(-6, 10), (6, 10), (6, 11.6), (5.6, 14.6), (4.4, 14.6), (3.6, 11.8), (1.4, 12.6), (0, 11.6), (-1.4, 12.6), (-3.6, 11.8), (-4.4, 14.6), (-5.6, 14.6), (-6, 11.6)]),
        shape("Beard", "Jaw", (0, 7, -13), "front", -13, 2, tufts(-7.6, 7.6, -0.6, 8.4, 3.0, 0, 7)),
        shape("SkirtB", "Body", (0, 11, 10.6), "front", 11.2, 2, tufts(-12.4, 12.4, 1.4, 14, 4.2, 0, 3)),
    ]
    b += shapes("Skirt", "Body", (12, 12, 2), "side", 12.8, 2, tufts(-7, 11, 1.6, 15, 3.6, 0, 5))
    b += shapes("Horn", "Hump", (8.6, 25, -4), "front", -4, 3.2, [(7.6, 24), (7.6, 28.4), (13, 30), (16.6, 34), (16.4, 40.6), (18, 41), (21, 35), (19.6, 29), (14.6, 25)])
    b += solids("ArmA", "Body", (10.6, 17, -5), (9.4, 17), (12.6, 20.6), (-17, -4.4))
    b += solids("ArmB", "ArmA*", (13.4, 16.6, -16), (8.6, 18.6), (11, 22), (-28, -15.6))
    b += shapes("Fringe", "ArmB*", (13.6, 12, -20), "side", 13.6, 6.4, tufts(-28, -15.6, 3.6, 13, 3.4, 0, 9))
    claw = [(-27, 24.6), (-33, 25.4), (-40, 23.6), (-46, 18.4), (-47.4, 15), (-45, 14.6), (-41, 16.6), (-37.4, 16.4), (-36.6, 14), (-34.6, 16), (-32.4, 14), (-32.4, 9), (-27, 9.4)]
    b += shapes("Claw", "ArmB*", (13.6, 16.6, -27.4), "side", 13.8, 7.6, claw)
    b += shapes("Thumb", "Claw*", (13.6, 12, -31.4), "side", 13.8, 5.4, [(-30, 13), (-33.6, 13.6), (-36, 11.8), (-38, 13.6), (-40, 11.4), (-45.6, 13), (-44, 9), (-39, 6), (-33, 6), (-30, 8)])
    leg = [(10, 14), (15, 17.4), (20, 17), (24.6, 12), (26.4, 4), (26, 0), (24.4, 0), (23, 5), (22, 8), (21, 5.6), (19.6, 10), (18, 7.6), (16.6, 12), (14, 9), (10, 10)]
    for k, z in enumerate((-2.4, 3, 8.4)):
        b += shapes(f"Leg{k + 1}", "Body", (11, 12, z), "front", z, 3.4, [(x + (0.8 if k == 1 else 0), y) for x, y in leg])
    return b


def yeti_skin(c, name, P):
    if name[:4] == "Horn":
        for j in range(c.h):
            for i in range(c.w):
                x, y, z = c.at(i, j)
                q = math.floor(abs(x) + 1.2 * (y - 24))
                c.put(i, j, P["horn2"] if q % 4 == 0 else P["horn"] if y < 36 else IVORY, y >= 36)
        return
    if name == "Fangs":
        return tooth_skin(c, IVORY, P["gum"], True, 1)
    if name == "Nose":
        c.fill(P["nose"])
        c.row(0, P["blue"])
        if c.face == "front":
            c.put(1, 2, (10, 14, 50))
            c.put(c.w - 2, 2, (10, 14, 50))
        return
    if name in ("Face", "Jaw"):
        c.fill(P["blue"])
        c.each(lambda x, y, z: P["deep"] if cloud(abs(x) if c.face == "front" else z, y, 12, 2.4) > 0.72 else P["pale"] if cloud(abs(x), y, 17, 2.4) < 0.18 else None)
        if name == "Face" and c.face == "front":
            m = c.w // 2
            c.rect(m - 6, -2, 12, 2, P["mouth"])
            for i in range(m - 6, m + 6, 2):
                c.put(i, -2, IVORY, True)
            for i, j in ((m - 7, -3), (m + 6, -3), (m - 7, -2), (m + 6, -2)):
                c.put(i, j, P["deep"])
            c.rect(m - 7, 9, 2, 1, P["deep"])
            c.rect(m + 5, 9, 2, 1, P["deep"])
        if name == "Jaw":
            if c.face == "top":
                c.fill(P["mouth"])
                c.rect(c.w // 2 - 2, 2, 4, c.h - 3, P["tongue"])
            elif c.face == "front":
                c.row(0, P["gum"])
        return
    if name[:4] in ("Claw", "Thum"):  # blue pincers coming out of white mittens
        fur_skin(c, P["fur"], P["fur2"], P["fur3"], name[:4], 7)
        for j in range(c.h):
            for i in range(c.w):
                x, y, z = c.at(i, j)
                e = -36.4 + 2.6 * h2("cuff", math.floor(y) // 2) if name[:4] == "Claw" else -34 + 2 * h2("cuff", math.floor(y) // 2)
                if z < e:
                    col = P["blue"] if c.on(i, j - 1) else P["pale"]
                    if not c.on(i, j + 1):
                        col = P["deep"]
                    if z < (-43.6 if name[:4] == "Claw" else -42.6):
                        col = P["horn2"]
                    c.put(i, j, col)
        return
    fur_skin(c, P["fur"], P["fur2"], P["fur3"], name.rstrip("LR"), 8 if name in ("Body", "Hump") else 6)
    if name[:3] == "Leg":
        for j in range(c.h):
            for i in range(c.w):
                x, y, z = c.at(i, j)
                if y < 6.6 and abs(x) > 22:
                    c.put(i, j, P["blue"] if y > 2.6 else P["horn2"])


YETI = dict(fur=(242, 248, 255), fur2=(178, 202, 242), fur3=(112, 144, 216), blue=(52, 126, 232), deep=(24, 72, 176), pale=(120, 190, 255), nose=(20, 50, 130), mouth=(84, 10, 60), tongue=(246, 110, 150), gum=(200, 60, 110),
            horn=(92, 84, 132), horn2=(40, 36, 82), lid=(24, 72, 176))
YETI_REST = both({"ArmAR": (0.12, -1.10, 0.05), "ArmBR": (-0.42, 0.62, 0), "ThumbR": (0.05, 0, 0)})


def yeti_steps(t, beats, swing=0.30, lift=0.30):
    out = {}
    for k in range(3):
        for sd, sg in (("L", -1), ("R", 1)):
            ph = TAU * beats * t + (math.pi if (k + (sd == "R")) % 2 else 0) - 0.3 * k
            out[f"Leg{k + 1}{sd}"] = (0, sg * (swing * math.sin(ph) + 0.22 * (1 - k)), sg * lift * max(0.0, math.cos(ph)))
    return out


def fluff(t, amp, n=1, ph=0.0):
    """every tuft swings a moment after the body"""
    w, w2 = amp * s(n * t, ph), amp * s(n * t, ph - 0.8)
    return {"SkirtR": (0, 0, 0.10 + w), "SkirtL": (0, 0, -0.10 + w), "SkirtB": (w2, 0, 0), "Beard": (1.3 * w2, 0, 0), "FringeR": (w2, 0, w), "FringeL": (w2, 0, w), "Mane": (0.35 * w2, 0, 0.2 * w), "Tuft": (0.5 * w2, 0, 0.6 * w)}


def yeti_swim(t):
    """swaggers like a gorilla: rolls its shoulders and swings the big mittens in turn"""
    p = add(YETI_REST, yeti_steps(t, 2), fluff(t, 0.10, 2), {
        "ArmAR": (0.16 + 0.22 * s(t), 0.12 * s(t, 0.8), 0), "ArmAL": (0.16 + 0.22 * s(t, math.pi), -0.12 * s(t, 0.8 + math.pi), 0), "ArmBR": (0.10 + 0.16 * s(t, -0.7), 0, 0), "ArmBL": (0.10 + 0.16 * s(t, math.pi - 0.7), 0, 0),
        "Face": (0.03 * s(2 * t), 0.08 * s(t, 0.5), 0.03 * s(t)), "Jaw": (-0.05 - 0.05 * s(2 * t), 0, 0), "Brow": (0.05 * s(t), 0, 0)}, both({"ThumbR": (-0.10 * pulse(t, 2, 0, 1), 0, 0)}))
    return p, (0.20 * s(t, 0.2), 0.30 + 0.12 * s(2 * t, 0.8), 0, 0.02 * s(2 * t), 0.09 * s(t, 0.6), 0.09 * s(t))


def yeti_chase(t):
    """knuckle run: both fists reach and haul, the rest of the furball bounces along behind"""
    g, q = s(t), s(t, -0.9)
    p = add(YETI_REST, yeti_steps(t, 2, 0.50, 0.45), fluff(t, 0.26, 1, -1.4), both({"ArmAR": (0.30 + 0.45 * g, 0.12, 0.10), "ArmBR": (0.12 + 0.38 * q, 0.06, 0), "ThumbR": (-0.30 * pulse(t, 1, 0.6, 1), 0, 0)}),
            {"Face": (0.10 * s(t, 0.6), 0.05 * s(t), 0), "Jaw": (-0.35 - 0.20 * s(2 * t), 0, 0), "Brow": (-0.10, 0, 0)})
    return p, (0, 1.75 + 0.60 * s(t, -0.4), 0.35 * s(t, 1.0), 0.05 + 0.16 * s(t, 0.7), 0.03 * s(t), 0.05 * s(2 * t))


def yeti_idle(t):
    k = pulse(t, 1, -0.6, 3)  # scratches its head with one enormous claw
    p = add(YETI_REST, yeti_steps(0, 2, 0, 0), fluff(t, 0.04), {
        "ArmAR": (1.15 * k, 0.30 * k, 0.45 * k), "ArmBR": (1.35 * k + 0.10 * k * s(7 * t), 0.35 * k, 0), "ClawR": (0.20 * k * s(7 * t, -0.6), 0, 0), "ThumbR": (-0.12 * k, 0, 0),
        "ArmAL": (0.05 * s(t, 1), 0, 0), "ArmBL": (0.05 * s(t), 0, 0), "ThumbL": (-0.10 * pulse(t, 2, 1, 3), 0, 0),
        "Face": (0.04 * s(t), 0.14 * s(t, 2.4) - 0.10 * k, 0.12 * k), "Jaw": (-0.05 - 0.10 * k, 0, 0), "Brow": (0.10 * k, 0, 0), "Tuft": (0, 0, 0.12 * k * s(7 * t))})
    return p, (0, 0.06 + 0.06 * s(t), 0, 0.02 * s(t), 0, 0.02 * s(t, 1) - 0.05 * k)


def yeti_sleep(t):
    """a snowdrift with a face: flat out like a rug, mittens spread, snoring"""
    b = s(t)
    legs = {f"Leg{k + 1}{sd}": (0, sg * 0.25 * (1 - k), sg * 0.42) for k in range(3) for sd, sg in (("L", -1), ("R", 1))}
    p = add(legs, both({"ArmAR": (-0.05, -1.0, 0), "ArmBR": (0.03, 0.45, 0), "ClawR": (0, 0.10, 1.25), "ThumbR": (0.10, 0, 0)}), {
        "Face": (-0.07 + 0.03 * b, 0, 0.05), "Jaw": (-0.04 - 0.07 * pulse(t, 1, 0.4, 1), 0, 0), "Brow": (-0.05, 0, 0), "Hump": (0.03 * b, 0, 0), "Tuft": (0.04 * b, 0, 0.05), "Beard": (1.30, 0, 0),
        "SkirtR": (0, 0, 0.95 + 0.04 * b), "SkirtL": (0, 0, -0.95 - 0.04 * b), "SkirtB": (-0.95 - 0.04 * b, 0, 0), "FringeR": (0.3, 0, 1.0), "FringeL": (0.3, 0, -1.0)})
    return p, (0, -1.60 + 0.12 * b, 0, 0, 0, 0)


def beat(t, a, b, n):
    """n fist pumps between a and b: right, left, right, left ..."""
    q = (t - a) / (b - a) * n
    if q < 0 or q >= n:
        return 0.0, 0.0
    k = math.sin((q % 1) * math.pi) ** 1.5
    return (k, 0.0) if int(q) % 2 == 0 else (0.0, k)


def yeti_wake(t):
    """the abominable snowman: up on its toes, both arms high, roaring and pumping its fists"""
    a, z = yeti_sleep(0), yeti_idle(0)
    pop = (add(yeti_steps(0, 2, 0, 0), both({"ArmAR": (0.7, -0.9, 0.3), "ArmBR": (0.3, 0.2, 0), "ThumbR": (-0.5, 0, 0)}), {"Face": (0.1, 0, 0), "Brow": (0.35, 0, 0), "SkirtR": (0, 0, 0.6), "SkirtL": (0, 0, -0.6), "Beard": (0.6, 0, 0)}), (0, 1.7, 0.5, 0.10, 0, 0))
    land = (add(YETI_REST, yeti_steps(0, 2, 0, 0), {"Face": (-0.08, 0, 0), "Brow": (-0.1, 0, 0)}), (0, -0.4, 0.4, -0.05, 0, 0))
    chest = (add(yeti_steps(0, 2, 0, 0), both({"ArmAR": (0.75, -1.00, 0.30), "ArmBR": (0.55, 0.40, 0), "ThumbR": (-0.45, 0, 0)}), {"Face": (0.26, 0, 0), "Jaw": (-0.85, 0, 0), "Brow": (-0.12, 0, 0), "Beard": (0.4, 0, 0)}), (0, 1.0, 0.2, 0.26, 0, 0))
    p, r = keys(t, (0, a), (0.13, pop, back_out), (0.27, land, ease_in), (0.42, chest, back_out), (0.84, chest), (1, z))
    br, bl = beat(t, 0.44, 0.86, 6)
    w = shiver(t, 0.40, 0.92, 8)
    out = lambda k, sg: {("ArmAR" if sg > 0 else "ArmAL"): (-0.55 * k, 0, -sg * 0.15 * k), ("ArmBR" if sg > 0 else "ArmBL"): (-0.75 * k, 0, 0)}
    p = add(p, out(br, 1), out(bl, -1), {"Face": (0, 0.07 * w, 0.04 * w), "Jaw": (0.06 * w, 0, 0), "Tuft": (0, 0, 0.15 * w), "Mane": (0, 0, 0.04 * w), "Beard": (0.15 * w, 0, 0)})
    return p, shift(r, 0, 0.12 * (br + bl), 0, 0, 0.05 * (br - bl), 0.05 * (br - bl))


def yeti_attack(t):
    """both fists over its head, then the ground pound"""
    rest = yeti_swim(0)
    high = (add(yeti_steps(0, 2, 0, 0), both({"ArmAR": (1.55, -0.20, 0.10), "ArmBR": (0.75, 0.20, 0), "ThumbR": (-0.35, 0, 0)}), {"Face": (0.22, 0, 0), "Jaw": (-0.85, 0, 0), "Brow": (-0.12, 0, 0), "Beard": (0.4, 0, 0)}, fluff(0, 0)), (0, 1.3, 1.6, 0.42, 0, 0))
    over = (add(yeti_steps(0, 2, 0, 0), both({"ArmAR": (0.95, -0.12, 0), "ArmBR": (0.40, 0.18, 0), "ThumbR": (-0.35, 0, 0)}), {"Face": (0.10, 0, 0), "Jaw": (-0.85, 0, 0), "Brow": (-0.12, 0, 0), "Beard": (0.8, 0, 0)}), (0, 2.6, -1.6, 0.05, 0, 0))
    pound = (add(yeti_steps(0, 2, 0, 0), both({"ArmAR": (-0.12, -0.45, 0), "ArmBR": (-0.05, 0.30, 0), "ThumbR": (0.10, 0, 0)}), {"Face": (0.14, 0, 0), "Jaw": (-0.10, 0, 0), "Brow": (-0.15, 0, 0), "Beard": (-0.3, 0, 0)}), (0, 0.35, -2.9, -0.10, 0, 0))
    hop = (add(yeti_steps(0, 2, 0, 0.1), both({"ArmAR": (0.12, -0.45, 0), "ArmBR": (0.06, 0.30, 0), "ThumbR": (0.05, 0, 0)}), {"Face": (0.10, 0, 0), "Jaw": (-0.35, 0, 0), "Brow": (-0.15, 0, 0)}), (0, 0.6, -2.7, -0.04, 0, 0))
    p, r = keys(t, (0, rest), (0.30, high, ease_out), (0.36, high), (0.44, over, ease_in), (0.5, pound, ease_in), (0.60, hop, ease_out), (0.68, pound, ease_in), (0.82, pound), (1, rest))
    w = (settle(t, 0.5, 9, 0.08) + 0.6 * settle(t, 0.68, 9, 0.07)) * (1 - smooth((t - 0.86) / 0.14))
    legs = {f"Leg{k + 1}{sd}": (0, 0, sg * 0.18 * abs(w)) for k in range(3) for sd, sg in (("L", -1), ("R", 1))}
    return add(p, legs, {"SkirtR": (0, 0, 0.4 * abs(w)), "SkirtL": (0, 0, -0.4 * abs(w)), "SkirtB": (-0.3 * w, 0, 0), "Tuft": (0.3 * w, 0, 0), "Beard": (0.5 * w, 0, 0), "Mane": (0.10 * w, 0, 0), "Face": (0.05 * w, 0, 0)}), shift(r, 0, 0.10 * w, 0, 0, 0, 0)


YETI_CLIPS = clipset("YetiCrabClips", (yeti_swim, yeti_chase, yeti_idle, yeti_sleep, yeti_attack, yeti_wake), (1.9, 0.72, 4.2, 4.4))


# ================================================================ 10. ICE NARWHAL
HORN = [(7, -36, -25.6), (6, -45.4, -35.4), (5, -54, -44.8), (3.8, -61.8, -53.4), (2.4, -68.6, -61.2)]


def ice_narwhal():
    b = [
        solid("Body", None, (0, 15, 0), 19, (6, 25), (-10, 9)),
        solid("Back", "Body", (0, 25, 0), 12, (24.6, 27), (-9, 8.4)),
        solid("Head", "Body", (0, 15, -9), 17, (7, 24), (-22, -9.4)),
        solid("Melon", "Head", (0, 17, -21), 13, (13, 24.6), (-27, -21.4)),
        solid("Snout", "Head", (0, 11, -21), 11, (9.6, 14), (-27.4, -21.4)),
        solid("Jaw", "Head", (0, 9.6, -13), 11, (6, 9.4), (-26, -12)),
        solid("Mid", "Body", (0, 15, 8), 14, (8, 23), (8.6, 20)),
        solid("TailBase", "Mid", (0, 15, 19), 8, (11, 19.4), (19.6, 29)),
        shape("Fluke", "TailBase", (0, 15, 28), "top", 15, 2.2, flukes(15.6, 27, 39)),
        shape("Collar", "Melon", (0, 19, -26), "front", -27.4, 2.6, [(-2, 26), (0, 30.4), (2, 26), (5, 27.6), (5, 23.6), (9, 23), (6, 19.6), (8.4, 16), (4.6, 15.4), (3, 12.6), (0, 14.4), (-3, 12.6), (-4.6, 15.4), (-8.4, 16), (-6, 19.6), (-9, 23), (-5, 23.6), (-5, 27.6)]),
        shape("Crown", "Head", (0, 24, -14), "side", 0, 3.4, [(-22, 23), (-21, 28), (-18.6, 30), (-17.4, 27.4), (-13, 34), (-11.6, 33.4), (-12, 28), (-9, 29.4), (-9.6, 23)]),
        shape("ShardA", "Back", (0, 27, -2), "side", 0, 3.8, [(-7, 26), (-6, 32), (-3, 35), (-2, 31), (2, 39), (3.6, 38.4), (3, 31.4), (7, 33), (6, 26)]),
        shape("Goatee", "Jaw", (0, 7, -25), "front", -25.4, 1.8, [(-4.6, 8.6), (4.6, 8.6), (4.4, 4.4), (3.2, 2.4), (2, 5), (0.7, -0.6), (-0.7, -0.6), (-2, 5), (-3.2, 2.4), (-4.4, 4.4)]),
    ]
    for k, (w, z0, z1) in enumerate(HORN):
        par = "Melon" if k == 0 else f"Horn{k}"
        b.append(solid(f"Horn{k + 1}", par, (0, 20, z1 - 0.8), w, (20 - w / 2, 20 + w / 2), (z0, z1), glow=(36, 178, 255), light=16 if k == 2 else 0))
        if k:
            r = w + 1.5
            b.append(solid(f"Ring{k}", f"Horn{k + 1}", (0, 20, z1 - 0.8), r, (20 - r / 2, 20 + r / 2), (z1 - 1.8, z1 - 0.2)))
    b += shapes("Brow", "Head", (8, 21, -15), "side", 8.6, 2.4, [(-22.6, 18.4), (-22.6, 20.8), (-17, 23), (-12, 23), (-12, 21.2), (-17, 20.6)])
    b += shapes("Flip", "Body", (9, 9.6, -4), "top", 9.6, 2.2, [(8.6, -8), (15, -8.4), (20, -5), (22.6, 1), (20, 4.6), (15, 3), (8.6, 0.6)])
    return b


def narwhal_skin(c, name, P):
    top, back, belly = P["top"], P["back"], P["belly"]
    if name in ("Collar", "Crown", "ShardA", "ShardB", "Goatee") or name[:8] == "Shoulder":
        return ice_skin(c, ICE, 0.6 if name != "Goatee" else 0.2, name)
    if name[:4] == "Ring":
        allbright(c, ICE[0])
        c.border(ICE[1])
        return
    if name[:4] == "Horn":
        return
    if name[:4] == "Brow":
        c.fill(back)
        c.row(0, mix(back, top, 0.5))
        return
    if name == "Fluke" or name[:4] == "Flip":
        c.fill(top if c.face == "top" else P["dapple"])
        c.each(lambda x, y, z: back if cloud(abs(x), z, 6, 2.4) > 0.66 else None)
        rimmed(c, back)
        c.each(lambda x, y, z: (ICE[1] if math.floor(abs(x) + z) % 3 else ICE[0]) if abs(x) > (12.6 if name == "Fluke" else 18.6) else None)
        return
    hide(c, P, {"Jaw": 30}.get(name, 13.4 if name in ("Head", "Melon", "Snout") else 12.4), 5, 1.5, 3)

    def dapple(x, y, z):  # moonlit dapples, dense on the back, thinning down the flank
        if c.face == "bottom" or y < 14.4 or c.face in ("front", "back") and name != "Melon":
            return None
        u, v = (z if c.face not in ("front", "back") else abs(x) + 40), (y if c.face not in ("top",) else 30 + abs(x))
        i, j = math.floor(u / 3), math.floor(v / 3)
        if h2("dp", i, j) < 0.34:
            a, b_ = (u / 3 - i) * 3, (v / 3 - j) * 3
            if a < 2 and b_ < (2 if h2("dq", i, j) < 0.5 else 1):
                return P["dapple"] if h2("dr", i, j) < 0.6 else back
        return None
    if name in ("Body", "Back", "Head", "Melon", "Mid", "TailBase"):
        c.each(dapple)
    if name in ("Head", "Snout"):
        if c.face == "bottom":
            c.fill(P["mouth"])
        elif c.side or c.face == "front":
            c.rect(0, -1, c.w - (4 if name == "Head" else 0), 1, P["lip"])
            if name == "Head":
                c.put(c.w - 4, -2, P["lip"])
    if name == "Jaw":
        c.fill(belly)
        if c.face == "top":
            c.fill(P["mouth"])
            c.rect(c.w // 2 - 1, 3, 3, c.h - 4, P["tongue"])


NAR = dict(top=(98, 100, 206), back=(56, 48, 140), belly=(240, 244, 255), dapple=(168, 180, 250), lip=(60, 40, 110), mouth=(132, 24, 84), tongue=(250, 130, 160), lid=(56, 48, 140))
TWIST = {f"Horn{k}": (0, 0, 0.42) for k in range(1, 6)}  # each piece of the horn is turned a little further: a drill


def nar_flip(t, amp, n=1, base=-0.10, sweep=0.0):
    return {"FlipR": (0.22 * amp * s(n * t, 1.4), sweep, base + 0.40 * amp * s(n * t)), "FlipL": (0.22 * amp * s(n * t, 1.4), -sweep, -base - 0.40 * amp * s(n * t))}


def nar_swim(t, amp=1.0):
    p = add(TWIST, stroke(t, 0.32 * amp), nar_flip(t, amp), {"Head": (0.08 * amp * s(t, 0.6), 0.06 * amp * s(t, 1.0), 0), "Jaw": (-0.04 - 0.04 * s(t, 1.0), 0, 0), "Goatee": (0.14 * amp * s(t, -0.6), 0, 0),
                                                             "Horn1": (0, 0, 0.10 * s(t))}, lr("Brow", x=0.04 * s(t, 1)))
    return p, (0.06 * amp * s(t, 1.0), 0.25 + 0.30 * amp * s(t, 0.9), 0, 0.08 * amp * s(t, -0.3), 0.03 * amp * s(t), 0.06 * amp * s(t, 0.6))


def nar_chase(t):
    """a joust: the lance stays dead level and slowly drills while the body gallops behind it"""
    a = 0.13 * s(t, 0.5)
    p = add(TWIST, stroke(t, 0.55, n=2), nar_flip(t, 0.8, 2, -0.1, 0.45), {"Head": (0.06 - a, 0.04 * s(2 * t), 0), "Jaw": (-0.14 - 0.08 * s(2 * t), 0, 0), "Goatee": (0.5 + 0.2 * s(2 * t), 0, 0), "Horn1": (0, 0, 0.55 * s(t))}, lr("Brow", x=-0.12))
    return p, (0.08 * s(t), 0.85 + 0.42 * s(t, -0.9), 0.30 * s(2 * t, 0.4), a, 0.03 * s(t), 0.12 * s(t, 0.9))


def nar_idle(t):
    """on guard duty: draws slow figures in the water with the tip of its horn"""
    p, r = nar_swim(t, 0.4)
    p = add(p, {"Head": (0.10 * s(2 * t, 0.4), 0.22 * s(t), 0.05 * s(t, 1)), "Horn1": (0, 0, 0.25 * s(t, 0.7))}, lr("Brow", x=0.06 * s(t, 2)))
    return p, r


def nar_sleep(t):
    """like a knight asleep over his sword: the point of the horn rests on the floor"""
    b = s(t)
    p = add(TWIST, {"Head": (-0.17 + 0.012 * b, 0.10, 0), "Jaw": (-0.03 * pulse(t, 1, 0, 1), 0, 0), "Mid": (0.04, 0.12, 0), "TailBase": (0.06, 0.20, 0), "Fluke": (0.02 + 0.03 * s(t, -1), 0.08, 0), "Goatee": (1.45 + 0.05 * b, 0, 0),
                    "FlipR": (0, 0.2, -0.14 - 0.02 * b), "FlipL": (0, -0.2, 0.14 + 0.02 * b)}, lr("Brow", x=0.08))
    return p, (0, -1.55 + 0.08 * b, 0, 0, 0, 0.03)


def nar_wake(t):
    """startled salute: horn straight up, a flourish, then on guard"""
    a, z = nar_sleep(0), nar_idle(0)
    jolt = (add(TWIST, {"Head": (0.30, 0, 0), "Jaw": (-0.15, 0, 0), "Mid": (-0.2, 0, 0), "TailBase": (-0.3, 0, 0), "Fluke": (-0.4, 0, 0)}, lr("Flip", z=0.55), lr("Brow", x=0.25)), (0, 1.0, 0.8, 0.22, 0, 0))
    bow = (add(TWIST, {"Head": (-0.12, 0, 0), "Mid": (0.15, 0, 0), "TailBase": (0.2, 0, 0), "Fluke": (0.3, 0, 0)}, lr("Flip", z=-0.3), lr("Brow", x=-0.05)), (0, 0.1, 0.8, -0.04, 0, 0))
    salute = (add(TWIST, {"Head": (0.34, 0, 0), "Jaw": (-0.65, 0, 0), "Mid": (-0.25, 0, 0), "TailBase": (-0.35, 0, 0), "Fluke": (-0.4, 0, 0)}, lr("Flip", y=-0.2, z=0.5), lr("Brow", x=-0.14)), (0, 2.6, 0.9, 0.72, 0, 0))
    p, r = keys(t, (0, a), (0.13, jolt, ease_out), (0.29, bow), (0.47, salute, back_out), (0.80, salute), (1, z))
    k = hump(t, 0.42, 0.94)
    c1, c2 = math.sin((t - 0.42) * TAU * 3.8), math.cos((t - 0.42) * TAU * 3.8)
    p = add(p, {"Head": (0.14 * k * c2, 0.20 * k * c1, 0), "Jaw": (0.06 * k * c1, 0, 0), "FlipR": (0, 0, 0.2 * k * c1), "FlipL": (0, 0, 0.2 * k * c1), "Fluke": (0, 0, 0.18 * k * c1)})
    p["Horn1"] = (0, 0, 0.42 + z[0]["Horn1"][2] * 0 + (z[0]["Horn1"][2] - 0.42) * smooth((t - 0.8) / 0.2) + 1.2 * k * c1)
    return p, r


def nar_attack(t):
    """en garde, back... and the whole whale goes off like an arrow, horn drilling"""
    rest = nar_swim(0)
    guard = (add(TWIST, {"Head": (0.30, 0.10, 0), "Mid": (0.24, 0, 0), "TailBase": (0.38, 0, 0), "Fluke": (0.5, 0, 0), "Jaw": (-0.10, 0, 0)}, lr("Flip", z=0.45), lr("Brow", x=-0.12)), (0, 0.9, 2.6, 0.10, 0, 0))
    level = (add(TWIST, {"Head": (0.02, 0, 0), "Mid": (0.28, 0, 0), "TailBase": (0.42, 0, 0), "Fluke": (0.55, 0, 0), "Jaw": (-0.05, 0, 0)}, lr("Flip", y=0.2, z=0.2), lr("Brow", x=-0.14)), (0, 0.4, 2.9, 0.0, 0, 0))
    thrust = (add(TWIST, {"Head": (-0.02, 0, 0), "Mid": (-0.12, 0, 0), "TailBase": (-0.20, 0, 0), "Fluke": (-0.45, 0, 0), "Jaw": (-0.30, 0, 0)}, lr("Flip", y=0.8, z=-0.15), lr("Brow", x=-0.14)), (0, 0.4, -4.2, -0.02, 0, 0))
    flick = (add(TWIST, {"Head": (0.36, 0, 0), "Mid": (0.10, 0, 0), "TailBase": (0.14, 0, 0), "Fluke": (0.3, 0, 0), "Jaw": (-0.45, 0, 0)}, lr("Flip", y=0.2, z=0.4), lr("Brow", x=-0.10)), (0, 0.9, -2.9, 0.16, 0, 0))
    p, r = keys(t, (0, rest), (0.24, guard, ease_out), (0.37, level), (0.5, thrust, ease_in), (0.62, thrust), (0.72, flick, back_out), (0.80, flick), (1, rest))
    w = settle(t, 0.5, 9, 0.09) * (1 - smooth((t - 0.8) / 0.2))
    p = add(p, {"Head": (0.05 * w, 0.05 * w, 0), "Mid": (0, 0.08 * w, 0), "Goatee": (0.5 * hump(t, 0.4, 0.8), 0, 0)})
    e = rest[0]["Horn1"][2]
    p["Horn1"] = (0, 0, e - 0.8 * ease_out(t / 0.34) + (TAU * 2 + 0.8) * smooth((t - 0.36) / 0.50))
    return p, r


NAR_CLIPS = clipset("IceNarwhalClips", (nar_swim, nar_chase, nar_idle, nar_sleep, nar_attack, nar_wake), (2.0, 0.9, 4.2, 4.6))


# ================================================================ the cast
def mob(species, template, boxes, P, skin, clips, studs, eyes):
    return Mob(species, template, boxes, P, painter(boxes, skin), clips, studs, eyes)


FOSSIL = ("Helicoprion", "Dunkleosteus", "GiantAmmonite", "TrilobiteKing", "Plesiosaur")
MOBS = [
    mob("Helicoprion", "Helicoprion", helicoprion(), HEL, helicoprion_skin, HEL_CLIPS, 24,
        [Eye("Head", 2, 3, 5, 5, white=(255, 214, 72), pupil=(34, 12, 20), ring=(66, 16, 30), pupil_at=(1, 1))]),
    mob("Dunkleosteus", "Dunkleosteus", dunkleosteus(), DUNK, dunk_skin, DUNK_CLIPS, 24,
        [Eye("Head", 4, 5, 5, 5, white=(255, 168, 32), pupil=(30, 12, 22), ring=(255, 236, 178), pupil_at=(1, 1))]),
    mob("Giant Ammonite", "GiantAmmonite", ammonite(), AMM, ammonite_skin, AMM_CLIPS, 20,
        [Eye("EyeL", 2, 2, 5, 5, "left", white=(255, 222, 104), pupil=(48, 16, 44), pupil_at=(1, 1)), Eye("EyeR", 2, 2, 5, 5, "right", white=(255, 222, 104), pupil=(48, 16, 44), pupil_at=(1, 1))]),
    mob("Trilobite King", "TrilobiteKing", trilobite(), TRI, trilobite_skin, TRI_CLIPS, 18,
        [Eye("EyeL", 0, 2, 5, 5, "left", white=(196, 255, 226), pupil=(44, 14, 76), pupil_at=(0, 1)), Eye("EyeR", 0, 2, 5, 5, "right", white=(196, 255, 226), pupil=(44, 14, 76), pupil_at=(0, 1)),
         Eye("EyeL", 0, 2, 6, 5, "front", white=(196, 255, 226), pupil=(44, 14, 76), pupil_at=(3, 1)), Eye("EyeR", 0, 2, 6, 5, "front", white=(196, 255, 226), pupil=(44, 14, 76), pupil_at=(0, 1))]),
    mob("Plesiosaur", "Plesiosaur", plesiosaur(), PLE, plesio_skin, PLE_CLIPS, 28,
        [Eye("Head", 2, 2, 5, 4, white=(255, 244, 178), pupil=(16, 30, 54), ring=(12, 46, 76), pupil_at=(1, 1))]),
    mob("Walrus Warlord", "WalrusWarlord", walrus(), WAL, walrus_skin, WAL_CLIPS, 20,
        [Eye("Head", 1, 3, 4, 4, "front", white=(255, 232, 150), pupil=(40, 14, 24), pupil_at=(1, 1)), Eye("Head", 0, 3, 4, 4, "side", white=(255, 232, 150), pupil=(40, 14, 24), pupil_at=(0, 1))]),
    mob("Frost Orca", "FrostOrca", frost_orca(), ORC, frost_orca_skin, ORC_CLIPS, 26,
        [Eye("Head", 1, 4, 5, 5, white=(70, 224, 255), pupil=(14, 18, 44), ring=(8, 10, 26), pupil_at=(0, 1))]),
    mob("Leopard Seal", "LeopardSeal", leopard_seal(), SEAL, leopard_skin, SEAL_CLIPS, 22,
        [Eye("Head", 3, 2, 5, 4, white=(255, 212, 62), pupil=(26, 14, 34), ring=(30, 34, 62), pupil_at=(1, 0))]),
    mob("Yeti Crab", "YetiCrab", yeti_crab(), YETI, yeti_skin, YETI_CLIPS, 20,
        [Eye("Face", 2, 4, 4, 5, "front", white=(255, 246, 190), pupil=(18, 22, 70), ring=(18, 50, 140), pupil_at=(2, 1))]),
    mob("Ice Narwhal", "IceNarwhal", ice_narwhal(), NAR, narwhal_skin, NAR_CLIPS, 26,
        [Eye("Head", 2, 5, 4, 4, white=(255, 255, 255), pupil=(30, 24, 90), ring=(40, 34, 110), pupil_at=(0, 1))]),
]


# ================================================================ checks and previews
def _one_lid(rects=boxlib.eye_rects):
    """an eye that covers its whole little box counts as a mirrored pair in boxlib: keep one eyelid"""
    def fn(m):
        seen, out = set(), []
        for e in rects(m):
            k = (e["box"], e["face"], tuple(round(v, 3) for v in e["at"]))
            if k not in seen:
                seen.add(k)
                out.append(e)
        return out
    return fn


boxlib.eye_rects = _one_lid()
for _m in MOBS:
    separate(_m)
    for _b in _m.boxes:
        _b.offset = tuple(_b.at[k] - _b.joint[k] for k in range(3))


def setup_render():
    return _plain_setup()


if __name__ == "__main__":
    run("LostTide", MOBS, "mobs_lost_a.py")
