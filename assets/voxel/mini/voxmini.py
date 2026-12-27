"""Detailed pixel models for the mini-game shows: the same small 3D pixels, colours and shading as the fish and the eggs.
The models themselves are in sea.py, treasure.py and show.py; this file turns their voxels into meshes.

    python assets/voxel/mini/voxmini.py look "Slam Shark" "Big Gem" views=a,s out=assets/voxel/out/mini/x.png
    python assets/voxel/mini/voxmini.py check                     every rule for every model (or the named ones)
    python assets/voxel/mini/voxmini.py final                     out/mini/final.png and final_moves.png
    python assets/voxel/mini/voxmini.py pack <folder>             text files for the stand-in (../standin_mini.luau)
Uploading: export_mini.py.

One model:  "Name": {"paint": fn(g), "h": studs per voxel, "lo": (x, y, z), "hi": (x, y, z), "tris": budget,
  "joints": {"Jaw": (x, y, z)}            where a moving part turns (becomes the PivotOffset of the part)
  "place": {"Seg2": ("Seg1", (x, y, z), yaw)}   a copy of a part: turned round the z axis (degrees), then moved. A copy of itself moves it
  "pose": {"Jaw": (axis, degrees)}        how it stands in final_moves.png
  "pivot": (x, y, z)                      the point of the sculpture that becomes (0, 0, 0)
  "clear": 40                             how see-through mat=2 is, in %}
Units are STUDS, +y is the front (-Z in Roblox), z is up, +x is its RIGHT side; (0, 0, 0) is the pivot of the model.
The first word of a piece name is the part in the game: "Body_stripe" -> Body. Body may also glow (Glow) and be see-through (Clear);
a part that moves is always one single mesh."""
import hashlib
import importlib.util
import json
import math
import os
import pickle
import re
import sys

import numpy as np
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
VOXEL = os.path.dirname(HERE)
sys.path.insert(0, VOXEL)
sys.path.insert(0, HERE)
import voxegg as ve  # noqa: E402  (also takes a slot on this shared PC)

vf = ve.vf
OUT = os.path.join(VOXEL, "out", "mini")
FILES = ("sea", "treasure", "show")
ORDER = ["Slam Shark", "Mega Jaw", "Golden Heart", "Giant Pearl", "Thief Crab", "Pearl Throne", "Ghost Galleon", "Cursed Chest", "Treasure Chest", "Gold Coin", "Big Gem",
         "Queen Jelly", "Jelly Star", "Current Serpent", "Boost Ring", "Finish Arch", "Champion Cup", "Podium Statue", "Firework Shell", "Boss Crown", "Victory Horn"]
SMALL = {"Golden Heart", "Gold Coin", "Big Gem", "Jelly Star"}
HERO = {"Slam Shark", "Mega Jaw", "Ghost Galleon", "Queen Jelly", "Current Serpent", "Champion Cup"}
BOTTOM = {"Pearl Throne", "Treasure Chest", "Cursed Chest", "Finish Arch", "Champion Cup", "Podium Statue"}  # these stand on z = 0
MOST_PARTS, MOST_MESH = 24, 9000


def most(name):
    return 1500 if name in SMALL else 18000 if name in HERO else 6000


class Mini(ve.Egg):
    """the grid of one model: every tool of voxfish.Grid and voxegg.Egg works, and these"""

    def __init__(self, name, h, lo, hi):
        side = math.ceil(max(-lo[0], hi[0]) / h) + 2
        # the planes y = 0 and z = 0 are borders between voxels, x = 0 is the middle of one
        j0, k0 = math.floor(lo[1] / h) - 2, math.floor(lo[2] / h) - 2
        shape = (2 * side + 1, math.ceil(hi[1] / h) + 2 - j0, math.ceil(hi[2] / h) + 2 - k0)
        vf.Grid.__init__(self, name, "side", h, (-(side + 0.5) * h, j0 * h, k0 * h), shape)
        self.x, self.y, self.z = self.centres()
        self.r = np.hypot(self.x, self.y)
        self.a = np.arctan2(self.x, self.y)

    def _put(self, mask, piece, col, over=True, **kw):
        kw = {"mat": 0, "flat": False, "tone": 0, **kw}
        return vf.Grid._put(self, mask, piece, col, over, **kw)

    def fin(self, root, span, long, y0, y1, thick, piece, col, tip=None, bend=1.0, over=False, rim=None, **kw):
        """a fin: grows from `root` along `span` (a direction in x, z), `long` studs. y0 = (back, front) at the root, y1 at the tip
        (both relative to the root). thick = (root, tip). rim: colour of its edge"""
        s = np.array([span[0], span[1]], float) / math.hypot(*span)
        u = (self.x - root[0]) * s[0] + (self.z - root[2]) * s[1]
        w = -(self.x - root[0]) * s[1] + (self.z - root[2]) * s[0]
        t = np.clip(u / long, 0, 1)
        k = t ** bend
        y = self.y - root[1]
        a, b = y0[0] + (y1[0] - y0[0]) * k, y0[1] + (y1[1] - y0[1]) * k
        half = np.maximum((thick[0] + (thick[1] - thick[0]) * t) / 2, 0.55 * self.h)
        m = (u >= 0) & (u <= long) & (y >= a) & (y <= b) & (np.abs(w) <= half)
        m = self._put(m, piece, col, over, **kw)
        if not over:
            pass
        if rim:
            self.fill(m & ((y - a < 1.6 * self.h) | (t > 0.86)) & self.pick("^" + piece + "$"), col=rim)
        return m

    def loft(self, axis, stops, piece, col, power=2.0, over=True, **kw):
        """a body along an axis (1 = y, 2 = z): stops = [(place, centre a, centre b, radius a, radius b), ...] in rising order;
        a = x, b = the other axis. power 2 = round, 4 = boxy"""
        s = np.asarray(stops, float)
        q = (self.x, self.y, self.z)
        t = q[axis]
        b = q[3 - axis]
        f = [np.interp(t, s[:, 0], s[:, i]) for i in range(1, 5)]
        inside = (t >= s[0, 0]) & (t <= s[-1, 0])
        with np.errstate(divide="ignore", invalid="ignore"):
            d = np.abs((self.x - f[0]) / np.maximum(f[2], 1e-6)) ** power + np.abs((b - f[1]) / np.maximum(f[3], 1e-6)) ** power
        return self._put(inside & (d <= 1), piece, col, over, **kw)

    def torus(self, c, axis, big, small, piece, col, squash=1.0, over=True, **kw):
        """a ring round `axis` (0, 1, 2). squash: thicker along the axis"""
        q = [self.x - c[0], self.y - c[1], self.z - c[2]]
        up = q.pop(axis)
        out = np.hypot(*q)
        return self._put(((out - big) / small) ** 2 + (up / (small * squash)) ** 2 <= 1, piece, col, over, **kw)

    def eye(self, at, r, side, piece, white="FFFFFF", iris=None, pupil="12121C", lid=0, minr=2.0, maxr=8, bulge=1):
        """a pixel eye on the outside, like the fish have. side: the direction it looks in, e.g. (1, 0, 0)"""
        before = self.id == self.piece("Eye")
        vf.stamp_eye(self, np.asarray(at, float), r, np.asarray(side, float), vf.hexrgb(white), vf.hexrgb(iris) if iris else None, vf.hexrgb(pupil), False, minr, maxr, lid, bulge)
        m = (self.id == self.piece("Eye")) & ~before
        self.id[m] = self.piece(piece)
        return m

    def flatart(self, rows, colours, at, px, sign=1, deep=1, piece="Body", glow=()):
        """pixel art on the front (sign = 1) or back (-1) of what is there, readable from that side. at = (x, z) of its middle.
        It paints the outermost voxels in y"""
        w, n = max(map(len, rows)), len(rows)
        i = np.floor(-sign * (self.x - at[0]) / px + w / 2 + 1e-6).astype(int)
        j = np.floor((at[1] - self.z) / px + n / 2 + 1e-6).astype(int)
        ok = (i >= 0) & (i < w) & (j >= 0) & (j < n)
        table = np.array([[ord(c) for c in r.ljust(w, ".")] for r in rows])
        letter = np.where(ok, table[np.clip(j, 0, n - 1), np.clip(i, 0, w - 1)], 0)
        solid = self.id > 0
        s = solid if sign < 0 else solid[:, ::-1]
        front = s & (np.cumsum(s, 1) <= deep)
        front = front if sign < 0 else front[:, ::-1]
        for c, col in colours.items():
            self.fill(front & (letter == ord(c)), piece, col, mat=1 if c in glow else 0, flat=True)


def part_of(name):
    return name.split("_")[0]


# ------------------------------------------------------------------------------------------------ one model
_all = {}


def models():
    if not _all:
        for f in FILES:
            p = os.path.join(HERE, f + ".py")
            if not os.path.exists(p):
                continue
            spec = importlib.util.spec_from_file_location("mini_" + f, p)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            key = hashlib.md5(open(p, "rb").read() + open(os.path.abspath(__file__), "rb").read()).hexdigest()[:10]
            for n, w in mod.MODELS.items():
                _all[n] = {**w, "key": key}
    return _all


def meshes(g, want):
    """{ mesh name: (quads, normals, colours) }, [{mesh, name, off, yaw, joint}]"""
    part = np.array([""] + [part_of(n) for n in g.names[1:]], dtype=object)[g.id]
    kinds_ = [p for p in dict.fromkeys(part_of(n) for n in g.names[1:]) if (part == p).any()]
    ms, first = {}, {}
    pivot = np.asarray(want.get("pivot", (0, 0, 0)), float)
    for p in kinds_:
        own = part == p
        sets = []
        plain = own & (g.mat == 0)
        if plain.any():
            sets.append(("", "", plain))
        clear = own & (g.mat == 2)
        if clear.any():
            sets.append(("Clear", "__t%02d" % want.get("clear", 40), clear))
        glow = own & (g.mat == 1)
        for i, c in enumerate(np.unique(g.out[glow], axis=0) if glow.any() else []):
            sets.append(("Glow" + (str(i + 1) if i else ""), "__n", glow & (g.out == c).all(-1)))
        first[p] = []
        for i, (kind, tail, m) in enumerate(sets):
            mean = np.clip(vf.rgb(vf.oklab(g.out[m & g.skin()] * 17.0).mean(0)[None])[0], 0, 255).round().astype(int)
            nm = (p if not i else kind if p == "Body" else f"{p}_{kind}")
            q, n, c = ve.quads(g, m, own)  # against its own part only: what moves away leaves no hole
            ms[f"{nm}__c%02X%02X%02X{tail}" % tuple(mean)] = (q, n, c)
            first[p].append((f"{nm}__c%02X%02X%02X{tail}" % tuple(mean), nm))
    joints = want.get("joints", {})
    place = want.get("place", {})
    parts = []
    for p in kinds_ + [k for k in place if k not in kinds_]:
        src, off, yaw = place.get(p, (p, (0, 0, 0), 0))
        j = joints.get(src)
        for mesh, nm in first[src]:
            nm = nm.replace(src, p, 1) if nm.startswith(src) else nm
            parts.append({"mesh": mesh, "name": nm, "part": p, "off": [float(v) for v in off], "yaw": float(yaw), "joint": None if j is None else [float(v) for v in np.asarray(j, float) - pivot]})
    return ms, parts


def spin(yaw):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def make(name):
    """{ meshes, parts, h, tris, calm, g } of a model; kept in out/mini/mesh until its file changes"""
    want = models()[name]
    keep = os.path.join(OUT, "mesh", name + ".pkl")
    if os.path.exists(keep):
        d = pickle.load(open(keep, "rb"))
        if d["key"] == want["key"]:
            return d
    g = Mini(name, want["h"], want["lo"], want["hi"])
    want["paint"](g)
    # crumbs of a few voxels that touch nothing
    lab, n = nd.label(g.id > 0, np.ones((3, 3, 3)))
    sizes = nd.sum(g.id > 0, lab, range(1, n + 1)) if n else []
    for i, s in enumerate(sizes):
        if s <= 5:
            g.clear(lab == i + 1)
    tones = {"scales": 0, "rays": 0.6, "grain": 0.7, "light": 1.5, **want.get("tones", {})}
    g.lo = g.lo - np.asarray(want.get("pivot", (0, 0, 0)), float)
    base, flat = g.mat.copy(), g.flat.copy()
    g.flat = flat | (base == 1)
    for calm in (tones.get("calm", 0.0), 0.5, 0.8, 1.0):  # too many triangles: quieter colours
        if calm < tones.get("calm", 0.0):
            continue
        g.mat = base.copy()
        soft = 1 - calm
        vf.shade(g, {**tones, "calm": calm, "grain": tones["grain"] * soft, "dither": tones.get("dither", 1) * soft})
        ms, parts = meshes(g, want)
        tris = sum(len(ms[p["mesh"]][0]) * 2 for p in parts)
        if tris <= want.get("tris", most(name)):
            break
    solid = np.argwhere(g.id > 0)
    edge = bool((solid.min(0) < 1).any() or (solid.max(0) > np.array(g.shape) - 2).any())
    lab, n = nd.label(g.id > 0, np.ones((3, 3, 3)))
    loose = sorted(int(s) for s in nd.sum(g.id > 0, lab, range(1, n + 1)))[:-1]
    bad = faces(g, ms)
    d = {"key": want["key"], "name": name, "meshes": ms, "parts": parts, "h": g.h, "lo": g.lo, "tris": tris, "calm": calm, "edge": edge, "loose": loose, "bad": bad, "size": g.shape}
    os.makedirs(os.path.dirname(keep), exist_ok=True)
    pickle.dump(d, open(keep, "wb"))
    return d


def faces(g, ms):
    """every face the player can see is covered by its mesh, in the right colour"""
    bad = []
    part = np.array([""] + [part_of(n) for n in g.names[1:]], dtype=object)[g.id]
    for p in sorted(set(part[g.id > 0])):
        own = part == p
        hard = own & (g.mat != 2)
        for ax, sg in vf.DIRS:
            open_ = hard & ~np.roll(hard, -sg, ax)
            done = np.zeros(g.shape, bool)
            for nm, (q, n, c) in ms.items():
                if part_of(nm.split("__")[0]) != p and not (p == "Body" and re.match(r"(Glow|Clear)", nm)):
                    continue
                if "__t" in nm:
                    continue
                for i in np.nonzero(n[:, ax] == sg)[0]:
                    k = np.round((q[i] - g.lo) / g.h).astype(int)
                    lo, hi = k.min(0), k.max(0)
                    if sg > 0:
                        lo[ax] -= 1
                    else:
                        hi[ax] += 1
                    s = tuple(slice(a, b) for a, b in zip(lo, hi))
                    done[s] |= (g.out[s] == c[i]).all(-1)
            miss = int((open_ & ~done).sum())
            if miss:
                bad.append(f"{p}: {miss} open faces towards {ax}{sg:+d}")
    return bad


def posed(d, pose=None):
    """the meshes of all parts where they stand, for a picture. pose: { part: (axis, degrees) }"""
    out = []
    pose = pose or {}
    for p in d["parts"]:
        q, n, c = d["meshes"][p["mesh"]]
        r = spin(p["yaw"])
        q, n = q @ r.T + p["off"], n @ r.T
        if p["part"] in pose:
            axis, deg = pose[p["part"]][:2]
            move = pose[p["part"]][2] if len(pose[p["part"]]) > 2 else (0, 0, 0)
            j = r @ np.array(p["joint"] or (0, 0, 0)) + p["off"]
            t = ve.turned(r @ np.asarray(axis, float), deg)
            q, n = (q - j) @ t.T + j + np.asarray(move, float), n @ t.T
        out.append({"n": p["mesh"], "q": q, "nrm": n, "c": c})
    return out


def box(d):
    v = np.concatenate([m["q"].reshape(-1, 3) for m in posed(d)])
    return v.min(0), v.max(0)


# ------------------------------------------------------------------------------------------------ rules
def test(name):
    want, d = models()[name], make(name)
    lo, hi = box(d)
    bad = list(d["bad"])
    if d["tris"] > most(name):
        bad.append(f"{d['tris']} triangles, {most(name)} is the most")
    if len(d["parts"]) > MOST_PARTS:
        bad.append(f"{len(d['parts'])} parts")
    names = [p["name"] for p in d["parts"]]
    if len(set(names)) != len(names):
        bad.append("two parts have the same name")
    for nm, (q, n, c) in d["meshes"].items():
        if len(q) * 2 > MOST_MESH:
            bad.append(f"{nm}: {len(q) * 2} triangles")
        w = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        if (np.sum(w * n, 1) <= 0).any():
            bad.append(nm + ": faces the wrong way round")
        k = np.round((q - q.reshape(-1, 3).min(0)) / d["h"])
        if k.max() + 35 > 126:
            bad.append(f"{nm}: {int(k.max())} voxels long, the stand-in can hold 91")
    for j in want.get("joints", {}):
        mine = [p for p in d["parts"] if p["part"] == j]
        if len(mine) != 1:
            bad.append(f"{j} moves but has {len(mine)} meshes")
    if d["edge"]:
        bad.append("touches the border of its grid")
    if [s for s in d["loose"] if s < 6]:
        bad.append(f"loose crumbs {d['loose']}")
    if name in BOTTOM and abs(lo[2]) > 1e-6:
        bad.append(f"stands at {lo[2]:.2f}, not on 0")
    return d, lo, hi, bad


def check(names):
    ok = True
    if set(models()) != set(ORDER):
        print("BAD  missing:", sorted(set(ORDER) - set(models())), "extra:", sorted(set(models()) - set(ORDER)))
        ok = False
    for nm in names or [n for n in ORDER if n in models()]:
        d, lo, hi, bad = test(nm)
        ok = ok and not bad
        s = hi - lo
        moving = models()[nm].get("joints", {})
        print(f"{'BAD ' if bad else 'ok  '} {nm}: {s[0]:.1f} wide, {s[2]:.1f} high, {s[1]:.1f} deep | {d['tris']} triangles, {len(d['parts'])} parts, calm {d['calm']:g}, loose {d['loose']}")
        print("      ", ", ".join(f"{p['name']} {len(d['meshes'][p['mesh']][0]) * 2}" for p in d["parts"]))
        if moving:
            print("       joints (Roblox x, y, z):", "; ".join(f"{r['name']} {tuple(round(v, 2) for v in r['joint'])}" for r in rows(nm, d) if "joint" in r))
        for b in bad:
            print("       !!", b)
    print("all ok" if ok else "NOT OK")
    return ok


# ------------------------------------------------------------------------------------------------ pictures
VIEWS = {**ve.VIEWS, "a": (32, 14), "l": (-40, 16), "s": (90, 5), "c": (212, 16)}


def picture(cells, size, across):
    """cells: [(name, view, posed?)]"""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("arialbd.ttf", max(15, size[0] // 24))
    rows = math.ceil(len(cells) / across)
    out = Image.new("RGB", (across * size[0], rows * size[1]))
    dr = ImageDraw.Draw(out)
    for i, (nm, view, pose) in enumerate(cells):
        x, y = i % across * size[0], i // across * size[1]
        try:
            d = make(nm)
            lo, hi = box(d)
            v = VIEWS[view] if isinstance(view, str) else view
            out.paste(ve.draw(posed(d, models()[nm].get("pose") if pose else None), *v, size), (x, y))
            s = hi - lo
            text = f"{nm}  {s[0]:.0f}x{s[2]:.0f}x{s[1]:.0f}  {len(d['parts'])}p {d['tris']}t" if max(s) >= 10 else f"{nm}  {s[0]:.1f}x{s[2]:.1f}x{s[1]:.1f}  {len(d['parts'])}p {d['tris']}t"
        except Exception as e:
            import traceback
            traceback.print_exc()
            text = f"{nm}: {e}"[:60]
        dr.text((x + 8, y + 6), text, fill=(255, 255, 255), font=font, stroke_width=2, stroke_fill=(20, 30, 50))
    return out


def main():
    sys.modules.setdefault("voxmini", sys.modules[__name__])
    mode, rest = sys.argv[1], sys.argv[2:]
    opt = dict(a.split("=", 1) for a in rest if "=" in a)
    names = [a for a in rest if "=" not in a]
    os.makedirs(OUT, exist_ok=True)
    if mode == "look":
        w = int(opt.get("w", 440))
        views = opt.get("views", "a").split(",")
        cells = [(n, v.strip("*"), "*" in v) for n in names or [n for n in ORDER if n in models()] for v in views]
        across = int(opt.get("across", max(1, 4 // len(views)) * len(views)))
        p = opt.get("out", os.path.join(OUT, "look.png"))
        picture(cells, (w, w), across).save(p)
        print(p)
        if "check" in opt:
            check([])
    elif mode == "check":
        sys.exit(0 if check(names) else 1)
    elif mode == "final":
        picture([(n, models()[n].get("view", "a"), False) for n in ORDER], (520, 480), 5).save(os.path.join(OUT, "final.png"))
        mv = [n for n in ORDER if models()[n].get("pose")]
        picture([(n, models()[n].get("pose_view", models()[n].get("view", "a")), True) for n in mv], (620, 540), 4).save(os.path.join(OUT, "final_moves.png"))
        print("final.png, final_moves.png")
    elif mode == "pack":
        folder = names[0]
        os.makedirs(folder, exist_ok=True)
        for nm in names[1:] or ORDER:
            d = make(nm)
            vf.PACK_H[nm] = d["h"]
            packed = {p["n"]: p for p in vf.pack(nm, d["meshes"])}
            head = {"meshes": [{"n": p["n"], "lo": p["lo"], "h": p["h"], "len": len(p["q"])} for p in packed.values()], "parts": rows(nm, d)}
            text = json.dumps(head) + "\n" + "".join(p["q"] for p in packed.values())
            back, at = text.split("\n", 1)[1], 0  # read it again the way the stand-in does
            for (q, n, c), m in zip(d["meshes"].values(), head["meshes"]):
                v = np.frombuffer(back[at:at + m["len"]].encode("ascii"), np.uint8).reshape(-1, 16).astype(int) - 35
                at += m["len"]
                if np.abs(v[:, :12].reshape(-1, 4, 3) * m["h"] + m["lo"] - q).max() > 1e-3 or (v[:, 12:15] != c).any() or v.min() < 0 or v.max() > 91:
                    raise SystemExit(f"{nm} {m['n']}: the text does not give the mesh back")
            for old in os.listdir(folder):
                if old.startswith(nm + "~"):
                    os.remove(os.path.join(folder, old))
            for i in range(0, len(text), 150000):
                open(os.path.join(folder, f"{nm}~{i // 150000 + 1}.txt"), "w", encoding="ascii", newline="").write(text[i:i + 150000])
            print(nm, len(d["parts"]), "parts", len(text), "letters")
    else:
        raise SystemExit("look, check, final or pack (upload files: export_mini.py)")


def rows(name, d):
    """what the game needs to know of every part, in Roblox axes: middle, size, yaw, joint"""
    out = []
    for p in d["parts"]:
        v = d["meshes"][p["mesh"]][0].reshape(-1, 3)
        lo, hi = v.min(0), v.max(0)
        r = spin(p["yaw"])
        mid = r @ ((lo + hi) / 2) + p["off"]
        row = {"mesh": p["mesh"], "name": p["name"], "at": ve.rob(mid), "size": [round(float(t), 4) for t in (hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1])], "yaw": p["yaw"]}
        if p["joint"] is not None:
            row["joint"] = ve.rob(r @ np.array(p["joint"]) + p["off"])
        out.append(row)
    return out


if __name__ == "__main__":
    main()
