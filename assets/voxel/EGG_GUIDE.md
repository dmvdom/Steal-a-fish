# Making the pixel eggs (art guide)

The 35 eggs players steal are **detailed 3D pixel eggs**, in the same style as the pixel fish. One tool, `voxegg.py`, turns your
voxels into the standing egg, the breaking egg of the hatch show, the crack lines and the places where light leaks out.
You only write one small paint function per egg.

## Who makes what
One file per set, `assets/voxel/eggs/<set>.py`, with `EGGS = {"Common": {...}, "Uncommon": {...}, ... "Secret": {...}}`.
Only change your own file. The game keeps these names, so an egg must fit its name:

| set | Common | Uncommon | Rare | Epic | Legendary | Mythic | Secret |
|---|---|---|---|---|---|---|---|
| `ocean` | Bubble | Kelp | Conch Shell | Coral | Pearl Clam | Magma | Abyss |
| `cosmic` | Stardust | Comet | Moon Shell | Nebula | Saturn Clam | Supernova | Black Hole |
| `dream` | Gumdrop | Swirl | Candy Shell | Glitch | Pixel Clam | Prism | Void |
| `lost` | Amber | Fossil | Frost | Mosaic | Cursed | Storm | Dragon |
| `galactic` | Slime | Capsule | Saucer | Planet | Alien | Galaxy | Universe |

(The old coarse designs, with the idea of each egg, are in `src/shared/ClamBuilder.luau`.)

## Commands
Run them in the project folder. The PC is shared: every job waits by itself for a free slot, so set `OMP_NUM_THREADS=1`,
give the command a timeout of 600000 ms, never start more than 2 at once, and never start a second copy of one that waits.
Put all the eggs you want to see in one command: a wait in the queue is much longer than an egg.
```
python assets/voxel/voxegg.py look ocean:Common ocean:Rare views=a,c,broken,size out=assets/voxel/out/eggs/<you>/1.png
python assets/voxel/voxegg.py check ocean
```
`look` views: `a` three quarter from the front (what players mostly see), `c` three quarter from behind, `f` front, `s` side, `b` behind,
`t` top, `u` below, `d` from high up, `crack` all crack lines lit, `broken` the pieces flying apart, `size` one strip with all eggs next to a player.
`w=560` bigger pictures, `across=6` pictures per row. An egg that breaks a rule has a red frame and the reason on it.
`python assets/voxel/voxegg.py sheet <folder>` makes the overview of all 35: `all35.png`, `silhouettes.png` (and which outlines are most alike) and `broken.png`.
`check` prints size, triangles, parts and tests the meshes: everything must say `ok`.

## One egg
```python
"Common": {
  "paint": bubble,                  # fn(g): makes all the voxels (needed)
  "high": 5.1,                      # studs from the ground to the very top; sets the size of a voxel = high / res
  "light": "96E1FF",                # colour of the light it gives, of its cracks and of the burst
  "fx": ("bubbles", "D2F5FF"),      # its little effect: bubbles snow drips sparks stardust embers smoke none
  "clear": 60,                      # how see-through mat=2 voxels are, in % (default 40)
  "inside": "FFD9A0",               # colour of the inside of the shell when it breaks (default: a lighter shade of the outside)
  "orbit": {"Orbit1": {"axis": Egg.axis(18, 40), "hub": (0, 0, 2.3), "turns": 0.1, "bob": 0.1}},   # what turns round the egg
  "tones": {"grain": 0.8, "light": 1.5, "crease": 1, "edge": 1, "dither": 1, "calm": 0},           # shading, 0 = off. calm 1 = plain colours
  "res": 40, "tris": 4800,          # leave these alone: they come from the rarity
  "cut": 0.68, "wall": 2,           # where the cap breaks off (part of the height) and how thick the shell is, in voxels
  # an entry of "orbit" can also have "skin": True: these parts are bits of the shell and turn golden or diamond with it
  "skin": "all",                    # glowing Shell voxels get the Golden / Diamond skin too (default: they keep glowing)
}
```
Only `paint` is needed; leave out what you don't change. (`from voxegg import Egg` works in an egg file.)

| | Common | Uncommon | Rare | Epic | Legendary | Mythic | Secret |
|---|---|---|---|---|---|---|---|
| voxels high (`res`) | 40 | 42 | 44 | 47 | 50 | 53 | 56 |
| triangles, whole egg | 4800 | 6200 | 6800 | 7800 | 9100 | 10600 | 12300 |
| meshes, whole egg | 7 | 7 | 8 | 9 | 10 | 12 | 14 |

These budgets are about 30 % higher than the first ones (Common 14 %, because Commons are on screen most often). Four eggs that lost
too many voxels have a number of their own in "tris": Bubble 5300, Kelp 6900, Magma 11600, Void 11600. Whatever an egg says, 13000 triangles for a
whole egg and 10000 for one mesh is the most.

Too many triangles? The tool first takes the fine shading out in steps (calm 0.3, 0.6, 1), then up to 16 % of the voxels, and refuses an
egg that is still 10 % over. The big light and shadow always stay.
The picture says where they are.
What costs triangles: every step and every change of colour. A plain round egg is about 1100 to 1500, so a Common has room for one or two big
shapes and a calm pattern. Upright walls, flat tops and few big steps are nearly free; balls, slanted things, small spots and wavy lines are dear.
`flat=True` on an ornament takes its shading away and saves a lot. A see-through shell costs double and a glowing ring about 1700: plan for them.

## Axes and sizes
Units are **studs**. `z = 0` is the ground, z is up, the axis of the egg is `x = y = 0`, and **+y is the front** (what players see in menus and
in the hatch show). Looking at the front, +x is on the left. A player is 5 studs high.

The egg has to fit under the glass of a hatchery, all ornaments included: at most **5.36 studs high** and **3.08 studs from the axis** on every
side, and orbit parts must fit all the way round. The tool measures this and refuses what doesn't fit. A body about 4.2 to 4.7 high and 2.0 to 2.3
in radius is a good egg. The lowest voxels stand on `z = 0`.

## Piece names
The first word decides what a voxel is, the rest is free (`Detail_horn`, `Orbit1_moon`):
- `Shell...` the egg itself. Golden, Diamond and Shiny eggs get their skin on it. Needed: it makes the wall, the pieces and the cracks.
- `Detail...` ornaments: leaves, horns, foam, rims, stickers. They keep their colours and fly away with the piece they sit on.
- `Body...` a little thing inside (only for a see-through shell). It stays till the burst, then it is gone.
- `Orbit1...`, `Orbit2...` turn round the egg; each needs an entry in `"orbit"`: `axis` it turns about, `hub` = the point it turns round,
  `turns` per second (0.03 to 0.15, minus = the other way), `bob` = studs up and down. A ring that only spins in itself is fine too.

Materials: `mat=0` normal, `mat=1` glows (every glowing colour is one more mesh: use one or two), `mat=2` see-through.
New voxels are solid unless you say `mat=`. The hollow of a filled egg costs nothing; empty it with `g.hollow()` only when the shell is see-through.

## Tools: `g`
Arrays over all cells, for masks of your own: `g.x g.y g.z`, `g.r` (distance from the axis), `g.a` (angle round it: 0 = front, + = towards +x, ±pi = behind),
`g.h` (size of a voxel), `g.id` (0 = empty), `g.col g.mat g.flat g.tone`. Combine masks with `& | ~`. Colours are hex. `flat=True` = no shading on it (eyes, gleams, signs).

Shapes (all return their mask; `over=False` only fills empty cells; all take `mat=`, `flat=`, `tone=`):
- `g.egg("Shell", col, r=2.2, high=4.6, z=0, belly=0.42, tip=1, squash=(1, 1))` an egg. belly = height of the widest place, tip 0.7 blunt .. 1.5 pointed
- `g.lathe([(radius, z), ...], piece, col, squash=)` any round outline, from the bottom up: shells, saucers, caps, stands
- `g.form(mask, piece, col)` voxels wherever your own mask is true: lobes, waves, facets, blocks
- `g.ball(p, r or (rx, ry, rz), piece, col)`, `g.box(low, high, piece, col)`, `g.tube(points, r or [r, ...], piece, col, flat=(1, 1, 1))` (flat = squash per axis), `g.sheet` a flat fin from an outline
- `g.ring(r, piece, col, z=, wide=, thick=, tilt=, turn=)` a flat ring; its axis is `Egg.axis(tilt, turn)`
- `g.crystal(p, d, long, r, piece, col, sides=6, tip=0.35)` a spike standing at p along d

Surface (use these after the shell is there):
- `g.outer("Shell")` the voxels you can touch from outside (not what is inside a see-through shell: use `g.pick` for that). `g.fill(g.outer("Shell") & mask, col=...)` paints them; with a piece name they become that piece
- `g.grow(mask, n, piece, col)` raises n layers on top (plates, scales, icing). `g.dig(mask, n)` sinks them in and returns the new bottom (cracks, craters)
- `g.points(n, seed, low, high)` n places spread evenly: `[(p, d), ...]` with the direction outward. `g.normal(p)`, `g.near(p, r)`
- `g.hollow(thick)`, `g.clear(mask)`, `g.pick(regex)`, `g.gradient(mask, axis, [hex, ...])` (axis 2 = from the ground up), `g.mirror()` (copies x > 0 to x < 0)

Patterns (masks, combine them with `outer`):
- `g.spiral(turns, arms, width, wave)`, `g.stripes(gap, width, wave, waves)`
- `g.cells(n, seed, edge)` -> (number of the stone per voxel, mask of the lines between): stones, scales, mosaic, cracked glass
- `g.art(rows, {letter: hex}, a=0, z=2.3, px=0.2, raised=0, piece=)` pixel art laid on the surface: a = where round the egg, `.` = nothing there

## Rules
- Around the height 1.6 to 2.2 studs there must be `Shell` nearly all the way round, or the breaking egg finds no wall.
- No loose crumbs in the air. Bigger things may float if they are `Orbit`.
- Look at `broken` for every egg: a cap, five sides and a bowl, with a lighter inside. An ornament must not be cut in silly pieces.
- The broken egg has at most 36 parts and 16000 triangles (`BROKEN_PARTS`, `BROKEN_TRIS`). The tool sees to it: bits of shell under 40 voxels go with
  the piece next to them, ornaments and orbit parts are never cut (a ring flies off with the cap), edges and the inside are cut in blocks. If that is
  not enough it stops little glowing spots from glowing (`merged`) and takes shading away (`plainer`); `check` says so.
- Each part carries its piece (0 cap, 1 to 5 sides, 6 the bowl that stays) in the attribute `Piece`; client/Roll goes by that.
- Look at `c` and `t` too: players walk round the eggs and see them from above.
- No fish eyes on an egg, unless the design asks for eyes.
- Original ideas only: nothing from films, other games or brands.

## What good looks like
- You know which egg it is as a thumbnail, and nobody mixes up two of the 35. Change the **outline**, not only the colours: horns, a cup, a ring, a split, a leaning tip.
- One clear idea per egg and 3 to 5 clear colours. One big thing, a few middle ones, a little fine detail. No confetti.
- Rarer = more special: Common simple and cute (one idea, no orbit), Epic with a clear extra and a glow, Legendary impressive, Mythic and Secret with orbit parts and glow all round.
- It still reads as an egg that something will hatch from.

## One full example: a simple bubble egg (the one in `eggs/ocean.py` has more to it)
```python
"""The Ocean's eggs (egg set 1). How it works: assets/voxel/EGG_GUIDE.md"""
import math

import numpy as np


def bubble(g):
    """Bubble Egg: a big soap bubble with a little fish swimming in it, standing in a cup of foam"""
    # the bubble: a see-through wall, empty inside
    g.egg("Shell", "7FD6FF", r=2.05, high=4.35, z=0.3, belly=0.46, mat=2, flat=True)
    # the cup of foam: six fat lobes in two steps, white and blue in turn, with a bed of sand in it.
    # (upright walls and few big steps cost far fewer triangles than round balls)
    edge = 1.95 + 0.55 * np.abs(np.sin(3 * g.a + 0.4)) ** 0.6
    foam = g.form((g.r < edge) & (g.z < 0.85), "Detail_foam", "A8E2FF", flat=True)
    foam |= g.form((g.r < edge - 0.35) & (g.z < 1.2), "Detail_foam", "A8E2FF", flat=True)
    g.fill(foam & (np.floor((3 * g.a + 0.4) / math.pi) % 2 == 0), col="FFFFFF")
    g.form((g.r < 1.45) & (g.z > 0.7) & (g.z < 1.2), "Detail_sand", "FFDD94", flat=True)
    g.hollow(2)
    # a little bubble that got away, on top
    g.ball((0, 0, 4.78), 0.36, "Detail_foam", "8FD9FF", over=False, flat=True)
    g.fill(g.outer("foam") & g.near((0.2, 0.24, 5.0), 0.24), col="FFFFFF")
    # the gleam of the bubble: a big and a small one at the top left, on both sides
    for a in (0.0, math.pi):
        for da, z, wide, high in ((0.85, 3.7, 0.5, 0.26), (1.1, 3.1, 0.16, 0.16)):
            d = (g.a - a - da + math.pi) % (2 * math.pi) - math.pi
            g.fill(g.outer("^Shell") & (np.abs(d) * 2 < wide) & (np.abs(g.z - z) < high), "Detail_gleam", "FFFFFF", mat=0)
    # what swims in it
    fish(g, 0.0, 0.0, 2.5)
    for x, y, high in ((-1.0, 0.5, 2.2), (1.1, -0.5, 2.0)):
        g.tube([(x, y, 1.3), (x, y, high)], 0.11, "Body_weed", "35B85C", over=False)


def fish(g, x, y, z):
    """a small yellow fish with a violet back, looking to +x"""
    b = "Body_fish"
    g.ball((x, y, z), (0.95, 0.42, 0.62), b, "FFD632", flat=True)
    g.fill(g.pick(b) & (g.z > z + 0.3), col="7A3FE0")
    for s in (-1, 1):
        g.tube([(x - 0.8, y, z), (x - 1.35, y, z + 0.45 * s)], [0.15, 0.26], b, "7A3FE0", flat=(1, 1.4, 1))
    g.tube([(x - 0.4, y, z + 0.55), (x + 0.2, y, z + 0.8)], [0.1, 0.17], b, "7A3FE0", flat=(1, 1.4, 1))
    for s in (-1, 1):  # the same eye on both sides
        side = g.pick(b) & ((g.y - y) * s > 0)  # (outer() does not see what is inside the egg)
        g.fill(side & g.near((x + 0.52, y + 0.32 * s, z + 0.14), 0.3), col="FFFFFF", flat=True)
        g.fill(side & g.near((x + 0.58, y + 0.32 * s, z + 0.12), 0.2), col="141420", flat=True)


EGGS = {
    "Common": {
        "high": 5.1,
        "paint": bubble,
        "clear": 72,
        "light": "96E1FF",
        "fx": ("bubbles", "D2F5FF"),
    },
}
```

## Into the game
- `python assets/voxel/voxegg.py pack <folder> ocean ...` writes text files; `standin_eggs.luau` builds `ReplicatedStorage.EggModels` from them in Studio, without uploading.
- `python assets/voxel/export_eggs.py make [sets]`, then `python assets/voxel/export_eggs.py pack` writes `assets/models/VoxEgg_NN.glb` and the import scripts.
- An egg that is not in `EggModels` keeps its old look, so a half finished set is no problem.
