"""Detailed pixel eggs: the same small 3D pixels, colours and shading as the pixel fish (voxfish.py), for the 35 eggs.
How to make one is in EGG_GUIDE.md.

    python assets/voxel/voxegg.py look ocean:Common cosmic:Secret views=a,c,broken,size out=assets/voxel/out/eggs/me.png
    python assets/voxel/voxegg.py check ocean                  numbers only: size, triangles, parts, does it fit the hatchery
    python assets/voxel/voxegg.py sheet <folder>               all 35 on one page: pictures, outlines, broken
    python assets/voxel/voxegg.py pack <folder> ocean lost     text files for the stand-in (standin_eggs.luau)
Uploading: export_eggs.py.

What one egg becomes (`make`, `whole`, `broken`):
  whole    a few meshes: Shell (the skin of a Golden egg goes on this one), Detail, one per glowing colour, see-through ones,
           Body (a little thing inside) and Orbit1, Orbit2 ... (turn round the egg)
  broken   the same voxels as a hollow shell with a lighter inside, cut into a jagged cap (piece 0), five sides (1 - 5) and the
           bowl that stays standing (6); plus the crack lines as boxes that lie on the shell
"""
import importlib.util
import json
import math
import os
import re
import sys
import types
import zlib

import numpy as np
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import voxfish as vf  # noqa: E402  (also takes a slot on this shared PC)

SETS = {"ocean": 1, "cosmic": 2, "dream": 3, "lost": 4, "galactic": 5}  # file name -> egg set (Config.eggSet)
RARITIES = ["Common", "Uncommon", "Rare", "Epic", "Legendary", "Mythic", "Secret"]
RES = {"Common": 40, "Uncommon": 42, "Rare": 44, "Epic": 47, "Legendary": 50, "Mythic": 53, "Secret": 56}  # voxels in `high`
BUDGET = {"Common": 4800, "Uncommon": 6200, "Rare": 6800, "Epic": 7800, "Legendary": 9100, "Mythic": 10600, "Secret": 12300}  # triangles
MOST_TRIS, MOST_MESH = 13000, 10000  # never more: a whole egg, one single mesh
# the broken egg is only on screen once at a time, but every part of it is moved every frame
BROKEN_PARTS, BROKEN_TRIS = 36, 16000
CRUMB = 40  # voxels: smaller bits of the shell that a cut leaves over go with the piece next to them
MOST_PARTS = {"Common": 7, "Uncommon": 7, "Rare": 8, "Epic": 9, "Legendary": 10, "Mythic": 12, "Secret": 14}
# The room inside a hatchery (GLASS_ROOM, GLASS_SIDE and LID_TOP in client/EggLife), where an egg stands at 1.1 times its size
# (server/PlotService). 0.1 is left so it can wobble. Orbit parts must fit all the way round.
TANK = 1.1
SIDE = 3.5 / TANK - 0.1  # 3.08 studs from the middle, measured round the axis
HIGH = 5.9 / TANK  # 5.36 studs: from here on PlotService shrinks the egg
WALL = 2  # voxels: how thick the shell of a broken egg is
PIECES = 5
NAMES = {
    "ocean": "Bubble Egg,Kelp Egg,Conch Shell,Coral Egg,Pearl Clam,Magma Egg,Abyss Egg",
    "cosmic": "Stardust Egg,Comet Egg,Moon Shell,Nebula Egg,Saturn Clam,Supernova Egg,Black Hole Egg",
    "dream": "Gumdrop Egg,Swirl Egg,Candy Shell,Glitch Egg,Pixel Clam,Prism Egg,Void Egg",
    "lost": "Amber Egg,Fossil Egg,Frost Egg,Mosaic Egg,Cursed Egg,Storm Egg,Dragon Egg",
    "galactic": "Slime Egg,Capsule Egg,Saucer Egg,Planet Egg,Alien Egg,Galaxy Egg,Universe Egg",
}
FX = ("bubbles", "snow", "drips", "sparks", "stardust", "embers", "smoke", "none")  # shared/ClamBuilder knows how they look


CALMER = (0.3, 0.6, 1.0)  # how the fine shading is taken back, step by step, when there are too many triangles


class BadEgg(Exception):
    def __init__(self, text, g=None):
        super().__init__(text)
        self.g = g  # what there is of it, for the picture


# ------------------------------------------------------------------------------------------------ the grid
class Egg(vf.Grid):
    """The voxels of one egg. Units are STUDS: z = 0 is the ground, z up, the axis of the egg is x = y = 0, and +y is the FRONT
    (what players see in menus and in the hatch show). Everything of voxfish.Grid works (ball, box, tube, sheet, fill, clear,
    pick, gradient, mirror, centres, at, pos), and these are for eggs. Masks are arrays over all cells: combine with & | ~."""

    def __init__(self, name, h):
        side = math.ceil(SIDE / h) + 2
        n = 2 * side + 1
        super().__init__(name, "egg", h, (-(side + 0.5) * h, -(side + 0.5) * h, -2 * h), (n, n, math.ceil(HIGH / h) + 5))
        self.x, self.y, self.z = self.centres()
        self.r = np.hypot(self.x, self.y)  # distance from the axis
        self.a = np.arctan2(self.x, self.y)  # angle round the axis: 0 = front, + = towards +x, pi = behind

    def _put(self, mask, piece, col, over=True, **kw):  # nothing goes under the ground, and new things are not see-through
        kw = {"mat": 0, "flat": False, **kw}
        return super()._put(mask & (self.z > 0), piece, col, over, **kw)

    # ---- shapes
    def form(self, mask, piece, col, over=True, **kw):
        """new voxels wherever a mask of your own is true, e.g. (g.r < 2) & (g.z < 1 + 0.3 * np.sin(5 * g.a)). Returns the mask"""
        return self._put(mask, piece, col, over, **kw)

    def lathe(self, profile, piece, col, squash=(1, 1), over=True, **kw):
        """turn an outline round the axis: profile = [(radius, z), ...] from the bottom up. squash: (0.8, 1) = narrower in x"""
        p = np.asarray(profile, float)
        rad = np.interp(self.z, p[:, 1], p[:, 0], left=-1, right=-1)
        return self._put(np.hypot(self.x / squash[0], self.y / squash[1]) <= rad, piece, col, over, **kw)

    def egg(self, piece="Shell", col="FFFFFF", r=2.2, high=4.6, z=0.0, belly=0.42, tip=1.0, squash=(1, 1), over=True, **kw):
        """an egg shape. belly: where it is widest (0 .. 1). tip: 1 = egg, 0.7 = blunt, 1.5 = pointed. Returns its mask"""
        t = np.linspace(0, 1, 80)
        u = np.where(t < belly, (belly - t) / belly, (t - belly) / (1 - belly))
        rad = r * np.where(t < belly, np.sqrt(np.clip(1 - u ** 2, 0, 1)), np.clip(1 - u ** (2 / tip ** 0.5), 0, 1) ** (0.5 * tip))
        return self.lathe(np.stack([rad, z + t * high], 1), piece, col, squash, over, **kw)

    def ring(self, r, piece, col, z=2.3, wide=0.5, thick=0.16, tilt=0, turn=0, over=False, **kw):
        """a flat ring (or a halo: wide = thick) round (0, 0, z). tilt: degrees, turn: which way it leans. Returns its mask.
        Its axis, for "orbit": g.axis(tilt, turn)"""
        n = self.axis(tilt, turn)
        q = np.stack([self.x, self.y, self.z - z], -1)
        up = q @ n
        out = np.linalg.norm(q - up[..., None] * n, axis=-1)
        return self._put((np.abs(up) <= max(thick / 2, 0.55 * self.h)) & (np.abs(out - r) <= wide / 2), piece, col, over, **kw)

    @staticmethod
    def axis(tilt=0, turn=0):
        t, a = math.radians(tilt), math.radians(turn)
        return np.array([math.sin(t) * math.sin(a), math.sin(t) * math.cos(a), math.cos(t)])

    def quiet(self, light=1.0):
        """the colours with only the big light and shadow, `light` = how strong"""
        old = self.out, self.mat.copy(), self.flat.copy()
        tw = {**self.tones, "calm": 1, "grain": 0, "dither": 0}
        for k in ("light", "crease", "edge"):
            tw[k] = tw.get(k, 1) * light
        self.flat |= self.mat == 1
        vf.shade(self, tw)
        out = self.out
        self.out, self.mat, self.flat = old
        return out

    # ---- places on the surface
    def outside(self):
        """empty cells that touch the open air (not the ones shut in inside the egg)"""
        lab, _ = nd.label(self.id == 0)
        return lab == lab[0, 0, 0]

    def outer(self, pattern="."):
        """the voxels you can see from outside, of the pieces that match"""
        return self.pick(pattern) & nd.binary_dilation(self.outside())

    def grow(self, mask, n=1, piece="Detail", col="FFFFFF", **kw):
        """raise: n layers of new voxels on top of the masked surface voxels. Returns the new ones"""
        new = np.zeros(self.shape, bool)
        for _ in range(n):
            new = nd.binary_dilation(mask | new) & (self.outside() | new)
        near = nd.distance_transform_edt(~mask) <= n + 0.2
        return self._put(new & near, piece, col, **kw)

    def dig(self, mask, n=1):
        """the opposite: the masked surface voxels sink in n deep, and keep their colours. Returns the new bottom"""
        for _ in range(n):
            under = nd.binary_dilation(mask) & (self.id > 0) & ~mask & ~self.outer()
            from_ = nd.distance_transform_edt(~mask, return_distances=False, return_indices=True)
            for a in (self.col, self.mat, self.flat, self.tone, self.id):
                a[under] = a[tuple(from_)][under]
            self.clear(mask)
            mask = under
        return mask

    def hollow(self, thick=2, pattern="^Shell"):
        """empty the inside, a wall of `thick` voxels is left. Only useful when the shell is see-through"""
        full = nd.binary_fill_holes(self.pick(pattern))
        deep = nd.distance_transform_edt(full) > thick + 0.05
        self.clear(deep & self.pick(pattern))
        return deep

    def points(self, n, seed=1, low=0.0, high=1.0, pattern="^Shell"):
        """n places spread evenly over the surface between two heights (0 .. 1 of the egg): [(place, outward direction), ...]"""
        s = self.outer(pattern)
        z = self.z[s]
        lo, hi = z.min(), z.max()
        p = np.stack([self.x[s], self.y[s], z], 1)
        p = p[(z >= lo + low * (hi - lo)) & (z <= lo + high * (hi - lo))]
        rng = np.random.RandomState(seed)
        out = [p[rng.randint(len(p))]]
        far = np.linalg.norm(p - out[0], axis=1)
        while len(out) < n:
            out.append(p[int(np.argmax(far + rng.rand(len(p)) * 0.15 * far.max()))])
            far = np.minimum(far, np.linalg.norm(p - out[-1], axis=1))
        return [(q, self.normal(q)) for q in out]

    def normal(self, p):
        """which way the surface looks at a place"""
        if not hasattr(self, "_soft"):
            f = nd.gaussian_filter((self.id > 0).astype(float), 2.0)
            self._soft = [-g for g in np.gradient(f)]
        i = tuple(np.clip(self.at(*p), 0, np.array(self.shape) - 1))
        v = np.array([g[i] for g in self._soft])
        return v / (np.linalg.norm(v) + 1e-9)

    def near(self, p, r):
        """all cells within r studs of a place"""
        return (self.x - p[0]) ** 2 + (self.y - p[1]) ** 2 + (self.z - p[2]) ** 2 <= r * r

    # ---- patterns (masks; use them with outer(), e.g. g.fill(g.outer("Shell") & g.spiral(3), col="FF0000"))
    def spiral(self, turns=2.0, arms=3, width=0.35, wave=0.0):
        """stripes that climb round the egg. width: 0 .. 1 of the space, turns: from bottom to top"""
        v = self.a / (2 * math.pi) * arms + self.z / 4.6 * turns + wave * np.sin(self.z * 3)
        return v % 1 < width

    def stripes(self, gap=0.8, width=0.4, wave=0.0, waves=5):
        """bands round the egg, `wave` studs up and down"""
        return (self.z + wave * np.sin(self.a * waves)) % gap < width

    def cells(self, n=60, seed=1, edge=0.05, **kw):
        """splits the surface into n stone-like cells: (number of the cell per voxel, mask of the lines between them)"""
        pts = np.array([p for p, _ in self.points(n, seed, **kw)])
        q = np.stack([self.x, self.y, self.z], -1)
        dist = np.linalg.norm(q[..., None, :] - pts, axis=-1)
        near = np.argmin(dist, -1)
        d = np.partition(dist, 1, -1)
        return near, d[..., 1] - d[..., 0] < edge + self.h * 0.9

    def art(self, rows, colours, a=0.0, z=2.3, px=None, piece=None, deep=0.8, raised=0, **kw):
        """pixel art laid on the surface, like a sticker: rows of letters, colours = {letter: hex}; '.' stays as it is.
        a: where round the egg (0 = front, radians), z: height of the middle, px: studs per letter (default: one voxel).
        raised: that many voxels thick, as `piece` (default "Detail")"""
        px = px or self.h
        w, t = max(len(r) for r in rows), len(rows)
        # seen from outside: +x is on the left when you look at the front
        u = -(self.x * math.cos(a) - self.y * math.sin(a))
        i = np.floor(u / px + w / 2 + 1e-6).astype(int)
        j = np.floor((z - self.z) / px + t / 2 + 1e-6).astype(int)
        ok = (i >= 0) & (i < w) & (j >= 0) & (j < t) & (self.x * math.sin(a) + self.y * math.cos(a) > 0)
        table = np.array([[ord(c) for c in r.ljust(w, ".")] for r in rows])
        letter = np.where(ok, table[np.clip(j, 0, t - 1), np.clip(i, 0, w - 1)], 0)
        skin = self.outer()
        done = np.zeros(self.shape, bool)
        for c, col in colours.items():
            m = skin & (letter == ord(c))
            if raised:
                m = self.grow(m, raised, piece or "Detail", col, **kw)
            else:
                self.fill(m, piece, col, **kw)
            done |= m
        return done

    def crystal(self, p, d, long, r, piece, col, sides=6, tip=0.35, over=False, **kw):
        """a pointed crystal or spike standing at p along d (e.g. from points()). tip: how much of it is the point"""
        d = np.asarray(d, float) / np.linalg.norm(d)
        q = np.stack([self.x - p[0], self.y - p[1], self.z - p[2]], -1)
        along = q @ d
        side = np.cross(d, [0, 0, 1.0]) if abs(d[2]) < 0.95 else np.array([1.0, 0, 0])
        side /= np.linalg.norm(side)
        u, v = q @ side, q @ np.cross(d, side)
        k = math.pi / sides
        ang = (np.arctan2(v, u) + k) % (2 * k) - k
        rad = r * np.clip((long - along) / (long * tip), 0, 1)
        return self._put((np.hypot(u, v) * np.cos(ang) <= np.maximum(rad, 0.5 * self.h * (along < long))) & (along > -r) & (along <= long), piece, col, over, **kw)


# ------------------------------------------------------------------------------------------------ one egg
def load(name):
    """EGGS of assets/voxel/eggs/<name>.py"""
    p = os.path.join(HERE, "eggs", name + ".py")
    spec = importlib.util.spec_from_file_location("egg_set_" + name, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.EGGS


def kind_of(name):
    """the moving part a voxel belongs to: Shell, Detail, Body or Orbit1 ..."""
    m = re.match(r"^(Shell|Detail|Body|Orbit\d+)", name)
    return m.group(1) if m else "Detail"


def kinds(g):
    return np.array([""] + [kind_of(n) for n in g.names[1:]], dtype=object)[g.id]


def tidy(g, want):
    """the inside: filled when nobody can see it, one light colour on the inner side of a see-through shell"""
    clear = g.mat == 2
    lab, _ = nd.label((g.id == 0) | clear)
    open_ = lab == lab[0, 0, 0]
    shut = (g.id == 0) & ~open_
    if shut.any():
        near = nd.distance_transform_edt((g.id == 0) | clear, return_distances=False, return_indices=True)
        g.id[shut] = g.piece("Shell")
        g.col[shut] = g.col[tuple(near)][shut]
        g.mat[shut] = 0
    inner = clear & (g.id > 0) & ~nd.binary_dilation(g.outside())
    if inner.any():
        c = vf.hexrgb(want["inside"]) if want.get("inside") else light_of(g.col[clear])
        g.fill(inner, col=c, flat=True)


def light_of(cols):
    """the lighter inside of a shell, from the colours outside"""
    lab = vf.oklab(np.asarray(cols, float)).mean(0)
    lab[0] = lab[0] + (1 - lab[0]) * 0.55
    lab[1:] *= 0.6
    return vf.rgb(lab[None])[0]


def make(set_, rarity, want=None):
    """the finished grid of an egg, shaded, inside its triangle budget; raises BadEgg when it breaks a rule of the game"""
    want = want if want is not None else load(set_)[rarity]
    n = want.get("res") or RES[rarity]
    most = want.get("tris") or BUDGET[rarity]
    tones = {"scales": 0, "rays": 0, "grain": 0.8, "light": 1.5, **(want.get("tones") or {})}
    first, calm, start = n, tones.get("calm", 0.0), tones.get("calm", 0.0)
    g = None
    for go in range(8):  # too many triangles: first quieter colours, then up to 16 % fewer voxels
        if g is None or g.n != int(round(n)):
            g = Egg(f"{set_}_{rarity}", want.get("high", 4.6) / n)
            want["paint"](g)
            tidy(g, want)
            base = g.mat.copy()
        g.mat = base.copy()
        flat = g.flat.copy()
        if "glow" not in tones:
            g.flat |= g.mat == 1  # glowing areas of an egg stay whole (voxfish draws lines through big ones)
        soft = 1 - calm
        vf.shade(g, {**tones, "calm": calm, "grain": tones["grain"] * soft, "dither": tones.get("dither", 1) * soft})
        g.flat = flat
        g.tones = tones
        g.want, g.set, g.rarity, g.n, g.calm = want, set_, rarity, int(round(n)), calm
        g.meshes = whole(g)
        g.tris = sum(len(m["q"]) * 2 for m in g.meshes)
        over = g.tris / most
        if over <= 1.03 or (calm >= 1 and n <= first * 0.841):
            break
        if calm < 1:
            calm = min([c for c in CALMER if c > calm + 0.01], default=1.0)
        else:
            n = max(n * max(0.86, min(0.96, over ** -0.5)), first * 0.84)
    rules(g)
    if g.tris > min(most * 1.1, MOST_TRIS) or max(len(m["q"]) * 2 for m in g.meshes) > MOST_MESH:
        raise BadEgg(f"{set_}:{rarity} has {g.tris} triangles, {most} is the most ({heavy(g)}): calmer patterns, fewer small or thin things", g)
    return g


def heavy(g):
    """where the triangles are"""
    return ", ".join(f"{m['n'].split('__')[0]} {len(m['q']) * 2}" for m in sorted(g.meshes, key=lambda m: -len(m["q"])))


def orbit_of(g, k):
    """how an orbit part turns: axis (unit), hub, turns per second, bob in studs"""
    o = (g.want.get("orbit") or {}).get(k)
    if not o:
        raise BadEgg(f'{k} has no entry in "orbit"')
    n = np.asarray(o.get("axis", (0, 0, 1)), float)
    return n / np.linalg.norm(n), np.asarray(o.get("hub", (0, 0, g.want.get("high", 4.6) / 2)), float), float(o.get("turns", 0.08)), float(o.get("bob", 0))


def rules(g):
    """what the game needs; everything wrong is told at once"""
    bad = []
    k = kinds(g)
    here = g.id > 0
    if not (k == "Shell").any():
        bad.append('no voxels called "Shell"')
    if (~np.isin(k[here], ["Shell", "Detail", "Body"]) & ~np.char.startswith(k[here].astype(str), "Orbit")).any():
        bad.append("piece names must start with Shell, Detail, Body or Orbit1, Orbit2 ...")
    still = here & ~np.char.startswith(k.astype(str), "Orbit")
    p = np.stack([g.x[here], g.y[here], g.z[here]], 1)
    e = g.h / 2
    reach = np.hypot(np.abs(p[:, 0]) + e, np.abs(p[:, 1]) + e).max()
    top, low = p[:, 2].max() + e, p[:, 2].min() - e
    ground = g.z[still].min() - e
    for o in sorted({v for v in np.unique(k[here].astype(str)) if v.startswith("Orbit")}):
        try:
            n, hub, turns, bob = orbit_of(g, o)
        except BadEgg as x:
            bad.append(str(x))
            continue
        m = k == o
        q = np.stack([g.x[m], g.y[m], g.z[m]], 1) - hub
        for t in np.linspace(0, 2 * math.pi, 24, endpoint=False):  # all the way round
            c, s = math.cos(t), math.sin(t)
            w = q * c + np.cross(n, q) * s + (q @ n)[:, None] * n * (1 - c) + hub
            reach = max(reach, np.hypot(w[:, 0], w[:, 1]).max() + e)
            top, low = max(top, w[:, 2].max() + e + abs(bob)), min(low, w[:, 2].min() - e - abs(bob))
    g.top, g.reach = float(top), float(reach)
    if top > HIGH + 1e-6:
        bad.append(f"it is {top:.2f} studs high, the hatchery has room for {HIGH:.2f}")
    if reach > SIDE + g.h * 0.51:
        bad.append(f"it reaches {reach:.2f} studs from the middle (turning included), the hatchery has room for {SIDE:.2f}")
    if low < -1e-6:
        bad.append(f"something is {-low:.2f} studs under the ground")
    if ground > 0.02:
        bad.append(f"it hangs {ground:.2f} studs over the ground: the lowest voxels must be at z = 0")
    fx = g.want.get("fx")
    if fx and fx[0] not in FX:
        bad.append(f'"fx" must be one of {", ".join(FX)}')
    if len(g.meshes) > MOST_PARTS[g.rarity]:
        bad.append(f"{len(g.meshes)} meshes, {MOST_PARTS[g.rarity]} is the most: use fewer glowing colours (each is a mesh) and see-through pieces")
    # crumbs: single voxels that touch nothing
    lab, n = nd.label(still & (k != "Body"), np.ones((3, 3, 3)))
    if n > 1:
        sizes = nd.sum(still, lab, range(1, n + 1))
        loose = int((sizes < 4).sum())
        if loose:
            i = np.argwhere(lab == int(np.argmin(sizes)) + 1)[0]
            bad.append(f"{loose} loose crumbs of 1 - 3 voxels, one at {np.round(g.pos(i), 2).tolist()}")
    if bad:
        raise BadEgg(f"{g.set}:{g.rarity}: " + "; ".join(bad), g)


# ------------------------------------------------------------------------------------------------ meshes
def quads(g, mask, solid):
    """The faces of the masked voxels, as few rectangles as possible: corners (n, 4, 3) in studs, normals, colours.
    A rectangle may run on inside the egg, where nobody can see it: that takes half the triangles of a round shape away.
    Faces against `solid` are left out; see-through voxels never hide a solid one."""
    clear = bool((g.mat[mask] == 2).any())
    hard = solid & (g.mat != 2)
    air = nd.label(~solid)[0] if clear else None  # a see-through wall is drawn from outside only, not from the hollow in it
    key = g.out[..., 0] * 256 + g.out[..., 1] * 16 + g.out[..., 2] + 1
    out, nrm, cols = [], [], []
    for ax, sg in vf.DIRS:
        nb = np.roll(hard, -sg, ax)
        if clear:
            show = mask & (np.roll(air, -sg, ax) == air[0, 0, 0])
            free = np.zeros(mask.shape, bool)
        else:
            show, free = mask & ~nb, nb
        n = [0.0, 0.0, 0.0]
        n[ax] = float(sg)
        flip = (ax == 1) == (sg > 0)
        u, w = [k for k in range(3) if k != ax]
        grid = np.moveaxis(np.where(show, key, np.where(free, -1, 0)), ax, 0)
        for s in np.nonzero((grid > 0).any((1, 2)))[0].tolist():
            here = grid[s]
            rows = here.tolist()
            left = here > 0
            for i, j in np.argwhere(left).tolist():
                if not left[i, j]:
                    continue
                k = rows[i][j]
                lo, hi, tries = 0, len(rows[i]) - 1, []
                for r in range(i, len(rows)):  # down row by row, as wide as every row allows
                    row = rows[r]
                    if row[j] != k and row[j] != -1:
                        break
                    q = j
                    while q > lo and (row[q - 1] == k or row[q - 1] == -1):
                        q -= 1
                    lo, q = q, j
                    while q < hi and (row[q + 1] == k or row[q + 1] == -1):
                        q += 1
                    hi = q
                    if tries and tries[-1][1:] == (lo, hi):
                        tries.pop()
                    tries.append((r, lo, hi))
                box = tries[0] if len(tries) == 1 else max(tries, key=lambda v: int(np.count_nonzero(left[i:v[0] + 1, v[1]:v[2] + 1] & (here[i:v[0] + 1, v[1]:v[2] + 1] == k))))
                r, lo, hi = box
                new = np.argwhere(left[i:r + 1, lo:hi + 1] & (here[i:r + 1, lo:hi + 1] == k))
                (i0, j0), (i1, j1) = new.min(0) + (i, lo), new.max(0) + (i + 1, lo + 1)
                part = left[i0:i1, j0:j1]
                part[here[i0:i1, j0:j1] == k] = False
                at = s + (1 if sg > 0 else 0)
                c = []
                for a, b in ((i0, j0), (i1, j0), (i1, j1), (i0, j1)):
                    pt = [0, 0, 0]
                    pt[ax], pt[u], pt[w] = at, a, b
                    c.append(pt)
                if flip:
                    c.reverse()
                out.append(c)
                nrm.append(n)
                cols.append(((k - 1) // 256, (k - 1) // 16 % 16, (k - 1) % 16))
    if not out:
        return np.zeros((0, 4, 3)), np.zeros((0, 3)), np.zeros((0, 3), int)
    return np.array(out) * g.h + g.lo, np.array(nrm), np.array(cols)


def split(g, k, cells):
    """{ part name: mask } of the given cells"""
    out = {}
    for part in sorted({v for v in np.unique(k[cells].astype(str)) if v}):
        m = cells & (k == part)
        solid, clear, glow = m & (g.mat == 0), m & (g.mat == 2), m & (g.mat == 1)
        for nm, q in ((part, solid), (part + "_clear", clear)):
            if q.any():
                c = np.clip(vf.rgb(vf.oklab(g.out[q] * 17.0).mean(0)[None])[0], 0, 255).round().astype(int)
                nm += "__c%02X%02X%02X" % tuple(c)
                if "_clear" in nm:
                    nm += "__t%02d" % int(g.glass.get(part, g.want.get("clear", 40)))
                out[nm] = q
        if glow.any():
            for c in np.unique(g.out[glow], axis=0):
                out[part + "_glow__c%02X%02X%02X__n" % tuple(int(v) * 17 for v in c)] = glow & (g.out == c).all(-1)
    return out


def whole(g):
    """[{n: part name, q, nrm, c}] of the egg as it stands in a nest"""
    k = kinds(g)
    out = []
    for nm, m in split(g, k, g.id > 0).items():
        part = kind_of(nm)
        solid = (g.id > 0) if not part.startswith("Orbit") else k == part  # what turns away must not leave a hole
        if not part.startswith("Orbit"):
            solid = solid & ~np.char.startswith(k.astype(str), "Orbit")
        q, n, c = quads(g, m, solid)
        if len(q):
            out.append({"n": nm, "q": q, "nrm": n, "c": c})
    return out


def tri(v):
    """a zigzag between -1 and 1"""
    return 4 * np.abs((v / (2 * math.pi)) % 1 - 0.5) - 1


def broken(g):
    """The egg for the hatch show (ClamBuilder.buildCracking), turned round so that its front looks at the camera there.
    Returns {"parts": [{n, piece, q, nrm, c}], "cracks": [(middle, size, order, piece)], "leaks": [(middle, size)]}
    It has to stay inside BROKEN_PARTS and BROKEN_TRIS, so it gets plainer in steps until it does."""
    merge = plain = 0
    while True:
        b = shatter(g, merge, plain)
        parts, tris = len(b["parts"]), sum(len(m["q"]) * 2 for m in b["parts"])
        if parts > BROKEN_PARTS and merge < 2:
            merge += 1
        elif tris > BROKEN_TRIS and plain < 3:
            plain += 1
        else:
            break
    b.update(tris=tris, plain=plain, merge=merge)
    return b


def shatter(g, merge=0, plain=0):
    """merge, for fewer parts: 1 = little glowing spots stop glowing; 2 = and all orbit parts fly off together.
    plain, for fewer triangles: 1 = the inside and the edges are made of bigger blocks; 2 = and quiet shading; 3 = and only half the light"""
    b = types.SimpleNamespace(h=g.h, lo=g.lo, glass=g.glass, want=g.want)
    for a in ("id", "out", "mat"):
        setattr(b, a, getattr(g, a)[::-1, ::-1].copy())
    if plain >= 2:
        b.out = g.quiet(1 if plain == 2 else 0.5)[::-1, ::-1].copy()
    k = kinds(g)[::-1, ::-1]
    x, y, z = g.x, g.y, g.z  # (the grid is even on both sides of the axis)
    orbit = np.char.startswith(k.astype(str), "Orbit")
    body = k == "Body"
    still = (b.id > 0) & ~orbit & ~body
    shell = k == "Shell"
    # 1) hollow: a wall of a few voxels, lighter inside. The hollow is cut out in blocks, that saves most of its triangles
    wall = g.want.get("wall", WALL)
    full = nd.binary_fill_holes(still)
    core = nd.binary_fill_holes(shell)
    deep, deep_s = nd.distance_transform_edt(full), nd.distance_transform_edt(core)
    keep = still & (~core | (deep <= wall + 0.05) | (shell & (deep_s <= wall + 0.05)))  # (ornaments outside it stay solid)
    size = 3 if plain >= 1 else 2
    keep |= still & ~blocks(full & ~keep, size)
    air = nd.label(~full)[0]
    air = air == air[0, 0, 0]
    inside = keep & ~nd.binary_dilation(air) & (b.mat == 0)
    skin = shell & nd.binary_dilation(air)
    inner = vf.lattice(vf.hexrgb(g.want["inside"]) if g.want.get("inside") else light_of(b.out[skin if skin.any() else shell] * 17.0))
    b.mat[keep & ~nd.binary_dilation(air) & (b.mat == 1)] = 0
    inside = keep & core & ~nd.binary_dilation(air) & (b.mat == 0)
    b.out[inside] = inner
    # 2) cut: a wavy rim round the bowl that stays standing, the cap on top, five sides between them
    egg_top = z[shell].max() + g.h / 2
    tall = max(float(z[b.id > 0].max() + g.h / 2), 0.1) + 0.5  # the box round the model: the Root sticks out half a stud below
    # (it goes along blocks of a few voxels: fewer and bolder steps in the edges)
    cx, cy, cz = (((np.floor(np.arange(n) / size) + 0.5) * size) * g.h + o for n, o in zip(g.shape, g.lo))
    x_, y_, z_ = np.broadcast_to(cx[:, None, None], g.shape), np.broadcast_to(cy[None, :, None], g.shape), np.broadcast_to(cz[None, None, :], g.shape)
    ang = np.arctan2(-y_, x_ + 1e-6)  # as Roblox sees it: Z = -y
    rim = tall * (0.38 + 0.07 * np.sin(5 * ang + 1)) + 0.10 * tri(17 * ang)
    cut = egg_top * g.want.get("cut", 0.68) + egg_top * 0.05 * tri(9 * ang + 0.7) + 0.05 * tri(23 * ang)
    cut = np.maximum(cut, rim + 0.55)
    zig = 0.13 * tri(z_ * 2 * math.pi / 1.1 + np.floor(ang * 2)) + 0.05 * tri(z_ * 2 * math.pi / 0.47)
    mid = (math.pi / 2 - 1) / 5  # middle of a side = where that line is highest
    side = np.floor((ang - mid + math.pi / PIECES + zig) / (2 * math.pi / PIECES)).astype(int) % PIECES + 1
    line = np.where(z_ > cut, 0, side)  # the crack lines go on down over the bowl
    where = np.where((line > 0) & (z_ < rim), 6, line)
    # 3) an ornament goes with the piece it sits on, unless it is wrapped round the egg
    near = np.ones((3, 3, 3))
    bins = np.floor((ang + math.pi) / (2 * math.pi) * 24).astype(int) % 24

    def parts_of(mask):
        lab, n = nd.label(mask, near)
        for i, box in enumerate(nd.find_objects(lab), 1):
            grown = tuple(slice(max(s.start - 1, 0), s.stop + 1) for s in box)
            yield grown, lab[grown] == i

    for box, here in parts_of(keep & ~shell & ~core):
        votes = np.bincount(where[box][here], minlength=7)
        big = max((s.stop - s.start - 2) * g.h for s in box)
        wrapped = len(np.unique(bins[box][here])) > 10
        if votes.max() > 0.7 * votes.sum() or big < 0.42 * egg_top or not wrapped:
            touch = nd.binary_dilation(here) & keep[box] & ~here & shell[box]
            if touch.any() and votes.max() <= 0.7 * votes.sum():
                votes = np.bincount(where[box][touch], minlength=7)
            where[box][here] = int(votes.argmax())
    # what turns round the egg is never cut: it flies off with the piece next to it; a ring goes up with the cap or lies down
    for box, here in parts_of(orbit):
        votes = np.bincount(where[box][here], minlength=7)
        ring = len(np.unique(bins[box][here])) > 10
        low = votes[6] > 0.5 * votes.sum()
        where[box][here] = 6 if low else 0 if ring or merge >= 2 else int(votes.argmax())
    # crumbs that the cuts leave over go with the piece they touch; the ones that touch nothing are gone
    for _ in range(2):
        for piece in range(7):
            for box, here in list(parts_of(keep & ~orbit & (where == piece))):
                if here.sum() >= CRUMB:
                    continue
                touch = nd.binary_dilation(here, near) & keep[box] & ~orbit[box] & ~here
                if touch.any():
                    where[box][here] = int(np.bincount(where[box][touch]).argmax())
                elif here.sum() < CRUMB / 2:
                    keep[box] &= ~here
    keep = keep | orbit
    if merge >= 1:  # a few glowing voxels are not worth a mesh of their own
        for piece in range(7):
            for kind in np.unique(k[keep & (where == piece) & (b.mat == 1)].astype(str)):
                m = keep & (where == piece) & (b.mat == 1) & (k == kind)
                cols = b.out[..., 0] * 256 + b.out[..., 1] * 16 + b.out[..., 2]
                for c in np.unique(cols[m]):
                    if (m & (cols == c)).sum() < 60 * merge:
                        b.mat[m & (cols == c)] = 0
    # 4) meshes: every piece on its own, so its edges show how thick the shell is. (Roll sees the piece in an attribute)
    parts = []
    for piece in range(7):
        cells = keep & (where == piece)
        for nm, m in split(b, k, cells).items():
            q, nn, c = quads(b, m, cells)
            if len(q):
                parts.append({"n": nm, "piece": piece, "q": q, "nrm": nn, "c": c})
    if body.any():
        for nm, m in split(b, k, body).items():
            q, nn, c = quads(b, m, body)
            parts.append({"n": nm, "piece": 0, "q": q, "nrm": nn, "c": c})
    # 5) the crack lines, as few boxes on the shell
    seen = keep & ~orbit & nd.binary_dilation(air) & (nd.distance_transform_edt(~core) <= 1.6) & (z > egg_top * 0.1)
    seam = np.zeros(seen.shape, bool)
    for ax in range(3):
        for d in (1, -1):
            o = np.roll(line, d, ax)
            seam |= seen & np.roll(keep & ~orbit, d, ax) & (o != line) & ((line == 0) | ((o != 0) & (line < o)))  # one voxel wide
    boxes = cover(seam, 60)
    cracks = []
    for lo, hi in boxes:
        c = (lo + hi) / 2 * g.h + g.lo
        box = tuple(slice(l, h) for l, h in zip(lo, hi))
        owner = np.bincount(where[box][seam[box]]).argmax() if seam[box].any() else 0
        order = (egg_top - c[2]) + math.hypot(c[0], c[1]) * 0.5
        cracks.append((c, (hi - lo) * g.h + 0.24 * g.h, order, int(owner)))
    # 6) where light leaks out before it hatches (EggLife): some of the same boxes, all round, on the egg as it stands
    leaks, pool = [], [(c * np.array([-1, -1, 1]), s) for c, s, _, _ in cracks if 0.24 < c[2] / egg_top < 0.8 and s.max() > 2.1 * g.h]
    for i in range(min(8, len(pool))):
        a, h = i * 2.4, 0.32 + 0.4 * ((i * 0.382) % 1)
        j = min(range(len(pool)), key=lambda j: abs((math.atan2(pool[j][0][0], pool[j][0][1]) - a + math.pi) % (2 * math.pi) - math.pi) + abs(pool[j][0][2] / egg_top - h))
        leaks.append(pool.pop(j))
    return {"parts": parts, "cracks": cracks, "leaks": leaks}


def blocks(mask, n):
    """only the part of a mask that is made of whole blocks of n x n x n voxels"""
    pad = [(0, -s % n) for s in mask.shape]
    m = np.pad(mask, pad)
    a, b, c = (s // n for s in m.shape)
    all_ = m.reshape(a, n, b, n, c, n).all((1, 3, 5))
    return all_.repeat(n, 0).repeat(n, 1).repeat(n, 2)[tuple(slice(0, s) for s in mask.shape)]


def cover(seam, most):
    """few boxes (at most 1 x 2 x 6 voxels) that cover the marked voxels: [(low corner, high corner)]"""
    left = seam.copy()
    out = []
    forms = [(6, 1, 2), (6, 2, 1), (1, 6, 2), (2, 6, 1), (1, 2, 6), (2, 1, 6), (3, 3, 1)]
    total = np.pad(left.astype(int), ((1, 6),) * 3).cumsum(0).cumsum(1).cumsum(2)  # sums of boxes, from their corners
    total = np.pad(total, ((0, 1),) * 3, mode="edge")
    nx, ny, nz = left.shape
    counts = {}
    for f in forms:
        n = np.zeros(left.shape, int)
        for i in (0, 1):
            for j in (0, 1):
                for k in (0, 1):
                    n += (-1) ** (3 - i - j - k) * total[i * f[0]:i * f[0] + nx, j * f[1]:j * f[1] + ny, k * f[2]:k * f[2] + nz]
        counts[f] = n
    while left.any() and len(out) < most:
        f = max(forms, key=lambda v: counts[v].max())
        lo = np.array(np.unravel_index(int(np.argmax(counts[f])), left.shape))
        s = tuple(slice(max(a, 0), a + n) for a, n in zip(lo, f))
        got = np.argwhere(left[s])
        if len(got) < (1 if len(out) < most * 0.8 else 2):
            break
        start = np.array([q.start for q in s])
        out.append((start + got.min(0), start + got.max(0) + 1))
        for i in got + start:
            left[tuple(i)] = False
            for v in forms:  # every box that would have held this voxel now holds one less
                c = tuple(slice(max(i[a] - v[a] + 1, 0), i[a] + 1) for a in range(3))
                counts[v][c] -= 1
    return out


# ------------------------------------------------------------------------------------------------ pictures, made from the real meshes
VIEWS = {"a": (25, 14), "f": (0, 5), "s": (90, 5), "b": (180, 5), "c": (205, 14), "t": (0, 80), "u": (30, -35), "d": (25, 38)}
SUN = np.array([-0.35, 0.45, 0.82]) / np.linalg.norm([-0.35, 0.45, 0.82])


def box_mesh(c, s, col, glow=False):
    """a plain box as a mesh, for the figure and the cracks"""
    q, n = [], []
    for ax, sg in vf.DIRS:
        a, b = [k for k in range(3) if k != ax]
        r = []
        for u, w in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p = [0, 0, 0]
            p[ax], p[a], p[b] = sg, u, w
            r.append(np.array(p) * np.asarray(s) / 2 + np.asarray(c))
        if np.cross(r[1] - r[0], r[2] - r[0])[ax] * sg < 0:
            r.reverse()
        q.append(r)
        v = [0.0, 0, 0]
        v[ax] = float(sg)
        n.append(v)
    return {"n": "Box__n" if glow else "Box", "q": np.array(q), "nrm": np.array(n), "c": np.repeat(np.asarray(col, float)[None] / 17, 6, 0)}


def figure(x=0.0, y=0.0):
    """somebody as tall as a player"""
    skin, shirt, legs = (240, 200, 160), (70, 140, 220), (50, 70, 120)
    return [box_mesh((x + p[0], y + p[1], p[2]), s, c) for p, s, c in (
        ((-0.5, 0, 1), (0.96, 1, 2), legs), ((0.5, 0, 1), (0.96, 1, 2), legs), ((0, 0, 3), (2, 1, 2), shirt), ((-1.5, 0, 3), (0.96, 1, 2), skin),
        ((1.5, 0, 3), (0.96, 1, 2), skin), ((0, 0, 4.6), (1.2, 1.2, 1.2), skin), ((0.27, 0.6, 4.7), (0.16, 0.06, 0.3), (30, 30, 40)), ((-0.27, 0.6, 4.7), (0.16, 0.06, 0.3), (30, 30, 40)))]


def draw(meshes, yaw, pitch, size, scale=None, look=None, bg=((126, 200, 226), (40, 112, 168))):
    """meshes with "q", "nrm", "c" (and "at", "turn": moved and turned pieces). Hidden faces are found by their winding, exactly
    like in the game: a face that is the wrong way round leaves a hole in the picture."""
    from PIL import Image
    W, H = size[0] * 2, size[1] * 2
    ya, pa = math.radians(yaw), math.radians(pitch)
    to = np.array([math.sin(ya) * math.cos(pa), math.cos(ya) * math.cos(pa), math.sin(pa)])
    right = np.array([-math.cos(ya), math.sin(ya), 0.0])
    up = np.cross(right, -to)
    sets = []
    for m in meshes:
        q, n = m["q"], m["nrm"]
        if "turn" in m:
            mid = m["about"]
            q, n = (q - mid) @ m["turn"].T + mid, n @ m["turn"].T
        sets.append((q + np.asarray(m.get("at", (0, 0, 0))), n, m))
    allq = np.concatenate([q.reshape(-1, 3) for q, _, _ in sets])
    sx, sy = allq @ right, allq @ up
    look = np.array([(sx.min() + sx.max()) / 2, (sy.min() + sy.max()) / 2]) if look is None else np.array([np.dot(look, right), np.dot(look, up)])
    k = scale * 2 if scale else min(W * 0.88 / np.ptp(sx), H * 0.86 / np.ptp(sy))
    grad = np.linspace(0, 1, H)[:, None, None]
    im = (np.array(bg[0]) * (1 - grad) + np.array(bg[1]) * grad).repeat(W, 1).astype(np.float32)
    depth = np.full((H, W), -1e9, np.float32)

    def paint(q, cols, alpha):
        p = np.stack([W / 2 + (q @ right - look[0]) * k, H / 2 - (q @ up - look[1]) * k, q @ to], -1)
        e1, e2 = p[:, 1] - p[:, 0], p[:, 3] - p[:, 0]
        det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        for i in np.nonzero(det < -1e-6)[0]:  # turned towards us (the picture has y down)
            x0, x1 = max(int(p[i, :, 0].min() - 0.5), 0), min(int(p[i, :, 0].max() + 1.5), W)
            y0, y1 = max(int(p[i, :, 1].min() - 0.5), 0), min(int(p[i, :, 1].max() + 1.5), H)
            if x0 >= x1 or y0 >= y1:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1] + 0.5
            dx, dy = xx - p[i, 0, 0], yy - p[i, 0, 1]
            u = (dx * e2[i, 1] - dy * e2[i, 0]) / det[i]
            v = (dy * e1[i, 0] - dx * e1[i, 1]) / det[i]
            d = p[i, 0, 2] + u * e1[i, 2] + v * e2[i, 2]
            ok = (u >= -1e-3) & (u <= 1.001) & (v >= -1e-3) & (v <= 1.001) & (d > depth[y0:y1, x0:x1])
            if alpha >= 1:
                im[y0:y1, x0:x1][ok] = cols[i]
                depth[y0:y1, x0:x1][ok] = d[ok]
            else:
                im[y0:y1, x0:x1][ok] = im[y0:y1, x0:x1][ok] * (1 - alpha) + cols[i] * alpha

    late = []
    for q, n, m in sets:
        c = m["c"] * 17.0
        if "__n" in m["n"]:
            c = np.minimum(c * 1.18 + 12, 255)
        else:
            c = np.minimum(c * (0.72 + 0.34 * np.clip(n @ SUN, 0, None) + 0.10 * n[:, 2])[:, None], 255)
        t = re.search(r"__t(\d+)", m["n"])
        if t:
            late.append((q, c, 1 - int(t.group(1)) / 100))
        else:
            paint(q, c, 1.0)
    for q, c, a in late:
        o = np.argsort(q.mean(1) @ to)
        paint(q[o], c[o], a)
    return Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)).resize(size, Image.LANCZOS)


def turned(axis, deg):
    n, t = np.asarray(axis, float) / np.linalg.norm(axis), math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    x, y, z = n
    return np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s], [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s], [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])


def scene(g, view, size):
    """one picture of an egg. Views: VIEWS, "crack" (all cracks lit, as in the hatch show), "broken" (the pieces fly apart)"""
    if view in VIEWS:
        return draw(g.meshes, *VIEWS[view], size)
    b = g.pieces = getattr(g, "pieces", None) or broken(g)
    # the show looks at the side that is behind here (the pieces are already turned round), 20 degrees off
    if view == "crack":
        glow = vf.hexrgb(g.want.get("light", "FFFFFF")) * 0.4 + 153
        return draw(b["parts"] + [box_mesh(c, s, glow, True) for c, s, _, _ in b["cracks"]], 200, 6, size)
    out = []
    for m in b["parts"]:
        if kind_of(m["n"]) == "Body":
            continue
        p = m["piece"]
        v = np.concatenate([q["q"].reshape(-1, 3) for q in b["parts"] if q["piece"] == p])
        mid = (v.min(0) + v.max(0)) / 2
        if p == 6:
            out.append(m)
        elif p == 0:
            out.append({**m, "at": (0, 0.5, 2.2), "turn": turned((1, 0, 0), 28), "about": mid})
        else:
            d = np.array([mid[0], mid[1], 0]) / (np.hypot(mid[0], mid[1]) + 1e-6)
            out.append({**m, "at": d * 1.9 + np.array([0, 0, 0.5]), "turn": turned((d[1], -d[0], 0.4), 24), "about": mid})
    return draw(out, 200, 22, size)


def picture(names, views, size=(420, 420), across=None):
    """a sheet: one row per egg and one column per view; "size" adds a row with all of them next to a player"""
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("arialbd.ttf", 16)
    except OSError:
        font = None
    strip = "size" in views
    views = [v for v in views if v != "size"]
    cols = max(1, (across or max(4, len(views))) // max(len(views), 1)) * max(len(views), 1)
    cells, eggs = [], []
    for s, r in names:
        try:
            g = make(s, r)
            eggs.append(g)
            info = f"{s}:{r}  {g.n}px  {len(g.meshes)} parts  {g.tris} tris  {g.top:.2f} high"
            for v in views:
                cells.append((scene(g, v, size), info))
        except Exception as e:  # the others still get their picture
            if not isinstance(e, BadEgg):
                import traceback
                traceback.print_exc()
            print("BAD ", e, file=sys.stderr)
            g = getattr(e, "g", None)
            for v in views:
                try:
                    im = scene(g, v, size)
                    ImageDraw.Draw(im).rectangle((0, 0, size[0] - 1, size[1] - 1), outline=(230, 40, 40), width=6)
                except Exception:
                    im = Image.new("RGB", size, (130, 30, 30))
                cells.append((im, "BAD: " + str(e)))
    rows = math.ceil(len(cells) / cols)
    wide = max(cols * size[0] if cells else 0, 1200 if strip else 0)
    low = 330 if strip and eggs else 0
    out = Image.new("RGB", (wide, rows * size[1] + low), (30, 60, 90))
    dr = ImageDraw.Draw(out)

    def write(x, y, text, w):
        words, line = text.split(" "), ""
        for t in words + [None]:
            if t is None or len(line) + len(t) > w // 9:
                dr.text((x, y), line, fill=(255, 255, 255), font=font, stroke_width=2, stroke_fill=(20, 30, 50))
                y, line = y + 20, ""
            line += (t or "") + " "

    for i, (im, info) in enumerate(cells):
        x, y = i % cols * size[0], i // cols * size[1]
        out.paste(im, (x, y))
        write(x + 8, y + 6, info, size[0] - 16)
    if low:
        row, x = figure(0, 0), -2.2
        for g in eggs:  # the picture looks at the front, so the next one stands at -x
            x -= g.reach + 0.5
            row += [{**m, "at": (x, 0, 0)} for m in g.meshes]
            x -= g.reach + 0.5
        k = min(wide / (abs(x) + 4), low / 6.4)
        out.paste(draw(row, 0, 8, (wide, low), k, (x / 2 + 0.6, 0, 2.6)), (0, rows * size[1]))
        write(8, rows * size[1] + 6, "size, next to a player", 400)
    return out


def sheet(folder, w=400):
    """the overview of all eggs: one row per set, one column per rarity. Prints the outlines that are most alike"""
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(folder, exist_ok=True)
    big, small = ImageFont.truetype("arialbd.ttf", 24), ImageFont.truetype("arialbd.ttf", 13)
    pages = {"all35": w, "broken": w, "silhouettes": 150}
    ims = {k: Image.new("RGB", (len(RARITIES) * v, len(SETS) * v), (240, 246, 250)) for k, v in pages.items()}
    masks = {}
    for y, s in enumerate(SETS):
        for x, r in enumerate(RARITIES):
            try:
                g = make(s, r)
            except BadEgg as e:
                print("BAD ", e, flush=True)
                g = e.g
            name = NAMES[s].split(",")[x]
            black = [{**m, "n": "x", "c": m["c"] * 0} for m in g.meshes]
            for page, im in (("all35", scene(g, "a", (w, w))), ("broken", scene(g, "broken", (w, w))),
                             ("silhouettes", draw(black, *VIEWS["a"], (150, 150), bg=((240, 246, 250), (240, 246, 250))))):
                if page == "silhouettes":
                    masks[name] = np.array(im.convert("L")) < 128
                f = small if page == "silhouettes" else big
                ink = {"fill": (30, 60, 110)} if page == "silhouettes" else {"fill": (255, 255, 255), "stroke_width": 3, "stroke_fill": (20, 30, 50)}
                ImageDraw.Draw(im).text((8, 4), name, font=f, **ink)
                ims[page].paste(im, (x * pages[page], y * pages[page]))
            print(name, flush=True)
    for k, im in ims.items():
        im.save(os.path.join(folder, k + ".png"))
    names = list(masks)
    alike = sorted(((masks[a] & masks[b]).sum() / (masks[a] | masks[b]).sum(), a, b) for i, a in enumerate(names) for b in names[i + 1:])[::-1]
    print("most alike outlines:", "; ".join(f"{a} / {b} {v:.2f}" for v, a, b in alike[:12]))


# ------------------------------------------------------------------------------------------------ files
def part_name(n):
    """the name in the game: Shell gets the skin of a variant, Body is taken away when the egg bursts"""
    k = kind_of(n)
    return "Orbit" if k.startswith("Orbit") else "Glow" if "__n" in n and k != "Body" else k


def bake(g):
    """everything the game gets of an egg: ({ mesh name: (quads, normals, colours) }, data)"""
    ms, rows = {}, []
    b = broken(g)
    for i, m in enumerate(g.meshes + b["parts"]):
        nm = f"{i:02d}_{m['n']}"
        ms[nm] = (m["q"], m["nrm"], m["c"])
        k = kind_of(m["n"])
        row = {"n": nm, "name": part_name(m["n"]), "piece": m.get("piece")}
        if k.startswith("Orbit") and "__n" not in m["n"] and ((g.want.get("orbit") or {}).get(k) or {}).get("skin"):
            row["skin"] = True  # it is a bit of the shell: golden on a Golden egg
        if g.want.get("skin") == "all" and k == "Shell":
            row["name"] = "Shell"
        if k.startswith("Orbit") and "piece" not in m:
            n, hub, turns, bob = orbit_of(g, k)
            v = m["q"].reshape(-1, 3)
            lo, hi = v.min(0), v.max(0)
            rel = (hub - (lo + hi) / 2) / np.maximum(hi - lo, 1e-6)  # in sizes of the part, so it still fits when the egg is scaled
            row.update(spin=rob(n * turns * 2 * math.pi), hub=rob(rel), bob=round(bob / max(hi[2] - lo[2], 1e-6), 4))
        rows.append(row)

    def boxes(v, more=lambda q: ()):
        return ";".join(" ".join("%g" % round(float(t), 3) for t in (*rob(q[0]), *(q[1][0], q[1][2], q[1][1]), *more(q))) for q in v)

    fx = g.want.get("fx") or ("", "")
    data = {
        "set": SETS[g.set], "rarity": g.rarity, "light": g.want.get("light", ""), "fx": fx[0], "fxColor": fx[1] if len(fx) > 1 else "",
        "cracks": boxes(b["cracks"], lambda q: (q[2], q[3])), "leaks": boxes(b["leaks"]), "parts": rows,
    }
    return ms, data


def rob(v):
    """grid directions -> Roblox (y up, the front looks to -Z)"""
    return [round(float(v[0]), 4), round(float(v[2]), 4), round(float(-v[1]), 4)]


def test(g):
    """the meshes themselves: every face the right way round, every mesh closed, and Roll takes the pieces the way they were cut"""
    b = broken(g)
    bad = []
    for m in g.meshes + b["parts"]:
        q, n = m["q"], m["nrm"]
        w = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        if (np.sum(w * n, 1) <= 0).any():
            bad.append(m["n"] + ": faces the wrong way round")
    for m in b["parts"]:  # every edge of a face lies on the grid, inside the box of its part
        if np.abs(np.round((m["q"] - g.lo) / g.h) * g.h + g.lo - m["q"]).max() > 1e-6:
            bad.append(m["n"] + ": corners off the grid")
    if len(b["parts"]) > BROKEN_PARTS or b["tris"] > BROKEN_TRIS:
        bad.append(f"the broken egg has {len(b['parts'])} parts and {b['tris']} triangles, {BROKEN_PARTS} and {BROKEN_TRIS} are the most: fewer glowing colours and small ornaments")
    have = {m["piece"] for m in b["parts"]}
    if not {0, 6} <= have or len(have) < 5:
        bad.append(f"the broken egg only has the pieces {sorted(have)}")
    if len(b["cracks"]) < 20:
        bad.append(f"only {len(b['cracks'])} cracks")
    return b, bad


def ask(words):
    """"ocean" = all eggs of the file, "ocean:Common" = one"""
    out = []
    for w in words:
        s, _, r = w.partition(":")
        if s not in SETS:
            raise SystemExit(f"no egg set called {s}: " + ", ".join(SETS))
        out += [(s, r)] if r else [(s, q) for q in RARITIES if q in load(s)]
    return out


def main():
    sys.modules.setdefault("voxegg", sys.modules[__name__])  # egg files may import voxegg: give them this one
    mode, rest = sys.argv[1], sys.argv[2:]
    opt = dict(a.split("=", 1) for a in rest if "=" in a)
    names = [a for a in rest if "=" not in a]
    if mode == "look":
        w = int(opt.get("w", 420))
        out = opt.get("out", os.path.join(HERE, "out", "eggs", "look.png"))
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        picture(ask(names), opt.get("views", "a,c,broken,size").split(","), (w, w), int(opt["across"]) if "across" in opt else None).save(out)
        print(out)
    elif mode == "check":
        for s, r in ask(names):
            try:
                g = make(s, r)
                b, bad = test(g)
                print(f"{'BAD ' if bad else 'ok  '} {s}:{r}  {g.n} voxels, {g.top:.2f} high, {g.reach:.2f} to the side, {g.tris} of {g.want.get('tris') or BUDGET[r]} triangles, {len(g.meshes)} parts ({heavy(g)})"
                      f"{' (made calmer to fit: %g)' % g.calm if g.calm > 0.5 else ''} | broken: {len(b['parts'])} parts, {b['tris']} triangles, {len(b['cracks'])} cracks{', plainer %d merged %d' % (b['plain'], b['merge']) if b['plain'] or b['merge'] else ''}", *bad, sep="\n     ")
            except BadEgg as e:
                print("BAD ", e)
    elif mode == "sheet":
        sheet(names[0])
    elif mode == "pack":
        folder = names[0]
        os.makedirs(folder, exist_ok=True)
        for s, r in ask(names[1:]):
            try:
                g = make(s, r)
            except BadEgg as e:
                print("BAD ", e)
                continue
            ms, data = bake(g)
            key = f"{SETS[s]}_{r}"
            vf.PACK_H[key] = g.h
            for row, p in zip(data["parts"], vf.pack(key, ms)):
                row.update(lo=p["lo"], h=p["h"], len=len(p["q"]), q=p["q"])
            text = "".join(p.pop("q") for p in data["parts"])
            text = json.dumps(data) + "\n" + text
            for old in os.listdir(folder):
                if old.startswith(key + "~"):
                    os.remove(os.path.join(folder, old))
            for i in range(0, len(text), 150000):
                open(os.path.join(folder, f"{key}~{i // 150000 + 1}.txt"), "w", encoding="latin1", newline="").write(text[i:i + 150000])
            print(key, len(ms), "meshes", len(text), "letters")
    else:
        raise SystemExit("look, check, sheet or pack (export: export_eggs.py)")


if __name__ == "__main__":
    main()
