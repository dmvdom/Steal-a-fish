"""The pictures of the pixel fish: assets/voxel/atlas.png (normal) and atlas_golden / _diamond / _cosmic / _rainbow.png.
Same squares, other colours; the steps are the ones in src/shared/FishSkins.luau.     python assets/voxel/skins.py"""
import os

import numpy as np

import voxfish as vf

RAMPS = {
    "golden": ["5a2c08", "a85a10", "e89a18", "ffcc33", "fff3b0"],
    "diamond": ["1c4a78", "3f93c8", "7fd4f2", "c4f3ff", "ffffff"],
    "cosmic": ["120a38", "3c1a8c", "8a35e0", "e06cff", "c8f4ff"],
}


def light(c):
    return np.clip(c @ np.array([0.3, 0.59, 0.11]) / 255, 0, 1)


def ramp(stops):
    s = np.array([vf.hexrgb(h) for h in stops], float)

    def f(c):
        t = light(c) ** 0.8 * (len(s) - 1)
        i = np.minimum(t.astype(int), len(s) - 2)
        return s[i] + (s[i + 1] - s[i]) * (t - i)[:, None]
    return f


def grey(c):
    v = 0.58 + 0.42 * light(c) ** 0.7
    return np.repeat(v[:, None], 3, 1) * 255


if __name__ == "__main__":
    vf.atlas().save(os.path.join(vf.HERE, "atlas.png"))
    for k, s in RAMPS.items():
        vf.atlas(ramp(s)).save(os.path.join(vf.HERE, f"atlas_{k}.png"))
    vf.atlas(grey).save(os.path.join(vf.HERE, "atlas_rainbow.png"))
