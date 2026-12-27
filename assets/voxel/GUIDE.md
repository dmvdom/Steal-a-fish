# Making the pixel fish (art guide)

All 225 hatchable fish are **detailed 3D pixel fish**: many small voxels, pixel-art shading, real depth. One tool,
`voxfish.py`, makes every fish, so they share one style. You only write *tweaks* for the fish that need them.

## Look first
```
python assets/voxel/voxfish.py look "Koi Dragon" Kraken views=a,s,f,t out=assets/voxel/out/<you>/x.png
```
Views: `a` three quarter (what players mostly see), `s` side, `f` front, `t` top, `b` behind, `u` below, `q` more from the front.
`w=700` bigger pictures, `across=3` columns, `n=50` other detail. A fish takes 2 to 6 seconds; 4 fish with 2 views is a good size.
Run at most 2 at the same time (`nice -n 10`, `export OMP_NUM_THREADS=1`): this computer is shared.
The label shows: size in voxels, number of parts, triangles. The tool keeps the triangles near the budget of the rarity by itself.

## Tweaks
One file per artist: `assets/voxel/tweaks/<group>.py` with `TWEAKS = { "Fish Name": {...} }`. A fish in no file, or with `{}`, is made automatically.
```python
"Fish": {
  "res": 60,                       # voxels along the longest side (default by rarity: 42 45 49 54 60 70 76)
  "eye": {"size": 1.3, "iris": "3BA7D8", "white": "FFFFFF", "pupil": "101018", "min": 2.4, "max": 6, "lid": 0.5,   # lid = angry/sleepy
          "bulge": 1, "at": [((x, y, z), radius, (1, 0, 0)), ...]},   # `at` = place them yourself (shape units, look direction). False = none
  "tones": {"grain": 1, "scales": 1, "rays": 1, "glow": 1, "light": 1, "crease": 1, "edge": 1, "dither": 1, "calm": 0},   # 0 = off, 2 = double
  "view": "side",                  # side | front | top: how it swims. Leave it alone unless it is wrong
  "shape": fn(parts) -> parts,     # change the smooth shape first: {piece name: (points n x 3, triangles m x 3)}
  "pad": 8,                        # that many empty cells more round the fish, when you add things that stick out
  "paint": fn(g),                  # sculpt and paint voxels, before the eyes are stamped
  "last": fn(g),                   # the same, after the eyes (glasses, brows, lashes)
  "blank": (view, lo, hi),         # no shape file: start empty in this box and make everything in paint
  "tris": 14000,                   # other triangle budget (avoid; never above 20000)
}
```
Axes in shape units: **+y = nose, +z = up, x = sideways** (x = 0 is the middle). Most fish are about 2 to 3 units long; print `g.lo`, `g.h`, `g.shape`, `g.names`.

`g` (class `Grid` in voxfish.py) has `id, col, mat (1 = glows, 2 = see-through), flat, tone` arrays and: `g.pick(regex)` mask by piece name, `g.fill(mask, piece, col, mat=, flat=, tone=)`,
`g.clear(mask)`, `g.centres()` → x, y, z arrays, `g.skin()`, `g.ball`, `g.box`, `g.tube`, `g.sheet` (flat fin from an outline), `g.gradient(mask, axis, [hex...])`, `g.mirror()` (copies x > 0 to x < 0), `g.spine(regex, joints)`.
`tweaks/odd.py` (Cube Puffer) is a complete fish made by hand.

## Rules the game needs
- Piece names decide how it swims: `Head...` (also Horn, Whisker, Mouth, Antenna, Snout, Sword, Teeth, Crown, Jewel, Lure, Crest, Claw) rides on the head; `Spine1_0, Spine1_1 ...` is the body from front to tail and bends;
  `SpineV1_n` bends up and down (whales, seahorse tails); `Arm1_n, Arm2_n`, `Tentacle1_n`, `Leg1_n`, `Flip1_n`, `Wing1_n` limbs from the body out; `Fin_pectoral_L/_R`, `Fin_dorsal ...` small fins. Something after the number is free: `Spine1_2_stripe`.
  A new thing gets the name of the part it sits on (`Head_scar`, `Spine1_1_saddle`), or it floats away when the fish swims. Side fish need `Head` + 3 or more spine pieces.
- Glow (`mat=1`) costs one part per colour and piece: use one or two glow colours in small accents, never whole bodies. At most about 30 parts, 40 for Secret.
- See-through (`mat=2`): only where it is the point of the fish.
- Left and right the same, unless the fish is meant to be odd (Flounder, Mismatched Seahorse).

## What good looks like
- You know what it is at the size of a thumbnail: strong silhouette, 3 to 5 clear colours, light belly, darker back.
- Real animals have the right body and markings. Fantasy fish have ONE clear idea, carried through the whole body.
- The face is the best part: big readable eyes with a white rim, dark pupil and one light pixel, level and equal on both sides, never two overlapping eyes, never a stray extra eye, never covered; a small mouth with character.
- Depth everywhere: fins with rays and a rim, brows, cheeks, gill marks, layered scales or plates. No large flat empty areas, no random dirt or confetti.
- No loose voxels, holes, or things that hang in the air without a reason (planets and rings may).
- Rarer = more special: Common simple and cute, Epic with a clear extra, Legendary impressive, Mythic and Secret jaw-dropping.
- Our own designs only: no characters, logos or designs from films, games or brands.

## Sharing the PC
`voxfish.py` starts with `pixel_slots.py`: every job runs at the lowest priority, 3 at a time (1 while the town videos record).
A job that waits says so. Give the command a long timeout (600000 ms) and don't start a second copy of it.
