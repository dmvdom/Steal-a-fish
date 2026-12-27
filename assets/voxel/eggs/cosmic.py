"""The Cosmic Depths' eggs (egg set 2). How it works: assets/voxel/EGG_GUIDE.md"""
import math

import numpy as np

from voxegg import Egg

TAU = 2 * math.pi


def soft_noise(g, size, seed):
    """a cloudy random field, about 0 .. 1, with spots of `size` studs"""
    from scipy import ndimage as nd
    f = nd.gaussian_filter(np.random.RandomState(seed).rand(*g.shape), size / g.h / 2.4)
    lo, hi = np.percentile(f, (3, 97))
    return (f - lo) / (hi - lo)


def twinkle(g, a, z, long=2, col="FFFFFF", mat=1, pattern="."):
    """a little four-pointed star on the surface at angle a, height z"""
    u = np.floor((g.x - 1.5 * math.sin(a)) / g.h + 0.499)  # straight from the front, so no arm falls between two pixels
    v = np.floor((g.z - z) / g.h + 0.499)
    near = g.y * math.cos(a) > 0
    m = near & (((np.abs(u) < 1) & (np.abs(v) <= long)) | ((np.abs(v) < 1) & (np.abs(u) <= long)))
    g.fill(g.outer(pattern) & m, col=col, mat=mat, flat=True)


# ------------------------------------------------------------------------------------------------ Common
def stardust(g):
    """Stardust Egg: a plump night-blue star standing on two feet, its five tips dipped in golden stardust"""
    big, mid = 2.82, 2.3
    dz = g.z - mid
    rho = np.hypot(g.x, dz)
    phi = np.arctan2(g.x, dz)
    edge = 1.62 + (big - 1.62) * ((1 + np.cos(5 * phi)) / 2) ** 1.25
    t = rho / edge
    g.form((t < 1) & (np.abs(g.y) < 1.75 * np.sqrt(np.clip(1 - t ** 2.2, 0, 1))), "Shell", "2B3FB0")
    g.fill(g.outer("Shell") & (rho < 1.5) & (g.y ** 2 > 1), col="3A55CC")
    dust = g.outer("Shell") & (rho + 0.45 * (soft_noise(g, 0.3, 4) - 0.5) > 2.02)
    g.fill(dust, "Detail_dust", "FFD24A")
    g.fill(dust & (rho > 2.45), col="FFEE99")
    for s in (0, math.pi):
        for a, z, n in ((0.42, 3.0, 2), (-0.5, 2.35, 1), (0.25, 1.5, 1)):
            twinkle(g, s + a, z, n, "FFF6C8")


# ------------------------------------------------------------------------------------------------ Uncommon
def comet(g):
    """Comet Egg: a ball of ice that has just landed in the snow, its burning blue tail still streams up far behind it"""
    c, R = np.array([-0.85, 0.0, 1.55]), 1.52
    streams = [  # the big one in the middle, one above and one below it, and one on each side
        ([(-0.6, 0, 1.9), (0.35, 0, 3.0), (1.45, 0, 4.05), (2.75, 0, 5.12)], [1.25, 0.86, 0.5, 0.1]),
        ([(-1.0, 0, 2.2), (-0.75, 0, 3.4), (-0.2, 0, 4.3), (0.7, 0, 5.08)], [1.0, 0.62, 0.36, 0.1]),
        ([(-0.3, 0, 1.3), (0.95, 0, 1.85), (1.95, 0, 2.55), (2.95, 0, 3.55)], [1.0, 0.64, 0.38, 0.1]),
        ([(-0.6, 0.6, 1.8), (0.3, 1.05, 2.75), (1.1, 1.4, 3.6), (1.95, 1.7, 4.55)], [0.8, 0.5, 0.3, 0.1]),
        ([(-0.6, -0.6, 1.8), (0.3, -1.05, 2.75), (1.1, -1.4, 3.6), (1.95, -1.7, 4.55)], [0.8, 0.5, 0.3, 0.1]),
    ]
    for p, r in streams:
        g.tube(p, r, "Detail_tail", "1C62D8", flat=(1, 0.85, 1))
    # from white hot at the ball to deep blue at the tips, with a jagged border between the colours
    far = np.sqrt((g.x - c[0]) ** 2 + g.y ** 2 + (g.z - c[2]) ** 2) + 0.12 * np.sign(np.sin(9 * np.arctan2(g.y, g.z - g.x)))
    tail = g.pick("tail")
    for d, col in ((4.0, "2B8CFA"), (3.2, "56C8FF"), (2.55, "B4F0FF")):
        g.fill(tail & (far < d), col=col)
    g.fill(tail & (far < 1.74), col="F2FFFF", mat=1)
    g.ball(tuple(c), R, "Shell", "C2E4FF")
    for a, z, r in ((0.2, 2.0, 0.44), (-1.0, 1.35, 0.4), (0.8, 1.0, 0.32), (3.3, 1.9, 0.46), (-2.2, 1.2, 0.42), (2.4, 1.0, 0.32), (-0.35, 0.95, 0.26)):
        s = math.sqrt(R ** 2 - (z - c[2]) ** 2)
        p = (c[0] + s * math.sin(a), s * math.cos(a), z)
        g.fill(g.outer("Shell") & g.near(p, r + 0.13), col="FFFFFF")
        g.fill(g.outer("Shell") & g.near(p, r), col="86BCEA")
    for k in range(7):
        a = k / 7 * TAU + 0.3
        s = 1 if k % 2 else 0.75
        g.crystal((c[0] + 0.95 * math.sin(a), 0.95 * math.cos(a), 0.1), (math.sin(a), math.cos(a), 0.75), 1.5 * s, 0.4 * s, "Detail_ice", "5ED2F5", sides=4, tip=0.7)


# ------------------------------------------------------------------------------------------------ Rare
def moon(g):
    """Moon Shell: a cratered crescent moon, pearly inside, that holds a golden egg between its horns"""
    big, c = 2.6, np.array([0, 0, 2.6])
    q = (g.x - c[0]) ** 2 + (g.y / 0.8) ** 2 + (g.z - c[2]) ** 2
    cut = (g.x - 0.2) ** 2 + (g.y * 0.2) ** 2 + (g.z - 3.8) ** 2
    g.form((q < big ** 2) & (cut > 1.78 ** 2), "Shell", "BFC3D6")
    inner = g.outer("Shell") & (cut < 1.95 ** 2) & (q < 2.45 ** 2)
    for a, z, r in ((0.4, 1.35, 0.55), (-0.62, 1.5, 0.4), (-0.05, 0.6, 0.28), (1.45, 2.7, 0.55), (2.75, 1.3, 0.58), (-2.5, 1.2, 0.42), (-1.6, 2.5, 0.55)):
        s = math.sqrt(big ** 2 - (z - c[2]) ** 2)
        p = (s * math.sin(a), 0.8 * s * math.cos(a), z)
        m = g.outer("Shell") & ~inner
        g.fill(m & g.near(p, r + 0.16), col="F1F2FA")
        pit = m & g.near(p, r)
        g.fill(pit, col="7C80A0")
        g.dig(pit, 1)
    g.fill(inner, col="FFD9EE", flat=True)
    e = (g.x - 0.2) ** 2 + g.y ** 2
    u = (g.z - 2.9) / np.where(g.z < 2.9, 0.84, 1.14)
    egg = g.form(e / 0.93 ** 2 + u ** 2 < 1, "Detail_egg", "FFCB33", over=False)
    g.fill(egg & (g.z > 3.25), col="FFE27A")
    for s in (0, math.pi):
        m = g.outer("egg") & (np.cos(g.a - s) > 0) & (np.hypot(g.x - 0.2, g.z - 3.05) < 0.5) & (np.hypot(g.x + 0.02, g.z - 3.2) > 0.42)
        g.fill(m, col="FFFBD0", mat=1)


# ------------------------------------------------------------------------------------------------ Epic
def nebula(g):
    """Nebula Egg: a dark egg full of new stars; the glowing gas streams out of it like the wings of a butterfly"""
    lobes = [(1.1, 3.1, 0.8), (1.75, 3.75, 0.88), (2.3, 4.3, 0.74), (2.5, 3.5, 0.5), (1.6, 4.4, 0.55), (2.7, 4.85, 0.34),
             (1.1, 1.8, 0.58), (1.75, 1.35, 0.66), (2.2, 0.85, 0.5), (2.25, 1.6, 0.36), (1.5, 0.75, 0.42), (2.6, 0.42, 0.32)]
    for x, z, r in lobes:
        g.ball((x, -0.16 * x, z), (r, 0.72 * r, r), "Detail_gas", "4338D6")
    g.mirror()
    gas = g.pick("gas")
    ax = np.abs(g.x)
    d = np.where(g.z > 2.4, np.hypot((ax - 0.8) * 0.9, g.z - 2.9 - (ax - 0.8) * 0.75), np.hypot((ax - 0.8) * 1.1, g.z - 1.9 + (ax - 0.8) * 0.6))
    d = d + 0.35 * np.sin(4 * np.arctan2(g.z - 2.4, ax)) * 0.5
    g.fill(gas & (d < 1.55), col="A93BE8")
    g.fill(gas & (d < 1.1), col="FF5FC8")
    g.fill(gas & (d < 0.6), col="FFC4EE")
    g.egg("Shell", "32176E", r=1.38, high=5.1, z=0, belly=0.42)
    g.fill(g.outer("Shell") & (np.sin(g.a * 2 + g.z * 1.9) > 0.74), col="FF7AD6", mat=1)
    for s in (0, math.pi):
        for a, z, n in ((0.1, 3.7, 1), (-0.35, 2.7, 2), (0.35, 1.6, 1)):
            twinkle(g, s + a, z, n)
        for x, z in ((2.0, 4.0), (-2.0, 4.0), (1.9, 1.25), (-1.9, 1.25)):
            m = g.outer("gas") & (np.cos(g.a - s) > 0) & (np.abs(g.x - x) + np.abs(g.z - z) < 0.2)
            g.fill(m, col="FFFFFF", mat=1, flat=True)


# ------------------------------------------------------------------------------------------------ Legendary
def saturn(g):
    """Saturn Clam: a banded planet that opens like a clam, with a pearl of light inside and its rings spinning round it"""
    r, c = 2.0, 2.05
    t = math.radians(28)  # the upper half is hinged at the back (-y) and opened
    hy, hz = -1.55, 2.2
    y = (g.y - hy) * math.cos(t) + (g.z - hz) * math.sin(t) + hy
    z = -(g.y - hy) * math.sin(t) + (g.z - hz) * math.cos(t) + hz
    lip = np.where(g.r > 1.6, 0.24 * np.cos(7 * g.a), 0)
    low = (g.x ** 2 + g.y ** 2) / r ** 2 + ((g.z - c) / 2.05) ** 2 < 1
    up = (g.x ** 2 + y ** 2) / r ** 2 + ((z - c) / 2.15) ** 2 < 1
    r2 = np.hypot(g.x, y)
    lip2 = 0.24 * np.cos(7 * np.arctan2(g.x, y))
    for m, h in ((low & (g.z < np.where(g.r > 1.6, 2.2 + lip, 1.95)), g.z), (up & (z > np.where(r2 > 1.6, 2.25 + lip2, 2.45)), z)):
        g.form(m, "Shell", "EFA94F")
        for lo, hi, col in ((0.45, 0.95, "B85F25"), (1.55, 2.85, "FFE7B0"), (3.3, 3.7, "B85F25")):
            g.fill(m & (h > lo) & (h < hi), col=col)
    g.fill(g.pick("Shell") & (((g.r < 1.62) & (g.z > 1.75) & (z < 2.3)) | ((r2 < 1.62) & (z > 2.3) & (z < 2.62) & (g.z > 2.2))), col="FF8FC4", flat=True)
    g.ball((0, 0.3, 2.55), 0.85, "Detail_pearl", "FFF6D0", mat=1, over=False)
    for rr, w, col in ((2.4, 0.22, "FFD24A"), (2.83, 0.4, "FF9ED8")):
        g.ring(rr, "Orbit1_ring", col, z=2.25, wide=w, thick=0.1, tilt=16, turn=25, mat=1)


# ------------------------------------------------------------------------------------------------ Mythic
def supernova(g):
    """Supernova Egg: the very moment a star bursts: a white-hot core, rays shooting out and the crust flying off in plates"""
    c = np.array([0, 0, 2.55])
    g.egg("Shell", "A82A18", r=1.6, high=4.3, z=0, belly=0.5)
    n, line = g.cells(20, 5, 0.1)
    rim = 2.6 + 0.4 * (4 * np.abs((g.a / TAU * 6) % 1 - 0.5) - 1)
    g.clear(g.pick("Shell") & (g.z > rim))
    g.ball((0, 0, 2.75), (1.32, 1.32, 1.35), "Detail_core", "FFF4B0", mat=1, over=False)
    s = g.outer("Shell")
    g.fill(s & (n % 3 == 0), col="DB4A24")
    g.fill(s & line, col="FFC833", mat=1)
    rays = [(0.0, 0.0, 1.0, 2.7)]
    for k in range(5):
        a = k / 5 * TAU + 0.26
        rays.append((math.sin(a) * 0.9, math.cos(a) * 0.9, 0.95, 3.25 if k % 2 == 0 else 2.6))
        a += TAU / 10
        rays.append((math.sin(a), math.cos(a), 0.2, 2.95 if k % 2 == 0 else 2.4))
    for x, y, z, long in rays:
        d = np.array([x, y, z]) / math.sqrt(x * x + y * y + z * z)
        g.crystal(c + d * 0.8, d, long - 0.8, 0.52, "Detail_ray", "FF8A1A", sides=4, tip=1.0)
    far = np.sqrt(g.x ** 2 + g.y ** 2 + (g.z - 2.55) ** 2)
    ray = g.pick("ray")
    g.fill(ray & (far < 1.9), col="FFD23C")
    g.fill(ray & (far > 2.45), col="F0441A")
    # the plates of crust that fly round it, glowing on the inside
    for k, (count, z, high, lo, wide) in enumerate(((4, 1.25, 0.62, 2.15, 0.62), (5, 2.12, 0.3, 2.6, 0.4)), 1):
        u = (g.a / TAU * count + 0.3 * k) % 1 - 0.5
        across = np.abs(u) * TAU / count * lo
        m = (across + 0.55 * np.abs(g.z - z) < wide + 0.12) & (np.abs(g.z - z) < high) & (across < wide)
        g.form(m & (g.r > lo) & (g.r < lo + 0.3), f"Orbit{k}_plate", "B8321C" if k == 1 else "DB4A24", over=False)
        g.fill(g.pick(f"Orbit{k}") & (g.r < lo + 0.12), col="FFC833", mat=1)


# ------------------------------------------------------------------------------------------------ Secret
def blackhole(g):
    """Black Hole Egg: a pitch-black egg standing in the whirlpool of light it swallows; rock is torn up from the ground"""
    g.lathe([(1.15, 0), (0.95, 0.35), (0.85, 0.8), (0.95, 1.3), (1.25, 1.9), (1.6, 2.6), (1.76, 3.1), (1.7, 3.5), (1.45, 3.92), (1.05, 4.2), (0.95, 4.28)], "Shell", "0B0714", flat=True)
    # the hole in its crown, with the last light round it and a beam shooting out
    g.fill(g.pick("Shell") & (g.r < 1.05) & (g.z > 4.08), col="B44BFF", mat=1)
    g.clear(g.pick("Shell") & (g.r < 0.78) & (g.z > 3.7))
    g.lathe([(0.4, 3.6), (0.3, 4.4), (0.12, 5.3)], "Detail_beam", "F2D9FF", mat=1, over=False)
    # the ground breaks up
    for k in range(7):
        a = k / 7 * TAU + 0.2
        s = (1.0, 0.7, 0.85)[k % 3]
        g.crystal((1.45 * math.sin(a), 1.45 * math.cos(a), -0.1), (0.55 * math.sin(a), 0.55 * math.cos(a), 1), 1.5 * s, 0.42 * s, "Detail_rock", "5A4A8C", sides=4, tip=0.6, flat=True)
    g.form((g.r < 1.75 + 0.15 * np.sin(7 * g.a)) & (g.z < 0.22), "Detail_rock", "3E3268", over=False, flat=True)
    # the whirlpool: three rings of light, each its own speed
    for k, (z, lo, hi, rise, cols) in enumerate(((2.75, 1.85, 3.06, 0.75, ("FFF0A0", "FF9A2A", "FF4A3A")), (1.95, 1.45, 2.3, 0.55, ("FF7AD0", "C23BFF")), (1.25, 1.1, 1.65, 0.4, ("8A5BFF",))), 1):
        t = (g.r - lo) / (hi - lo)
        on = (t > 0) & (t < 1)
        up = z + rise * np.floor(np.clip(t, 0, 0.99) * len(cols)) / len(cols)  # one step for each colour
        arm = (g.a / TAU * 3 - 0.5 * t) % 1
        m = on & (g.z > up) & (g.z < up + 0.24) & ((arm < 0.7) | (t < 0.34) | (k == 3))
        g.form(m, f"Orbit{k}_disk", cols[0], over=False, mat=1)
        for i in range(1, len(cols)):
            g.fill(g.pick(f"Orbit{k}") & (t > i / len(cols)), col=cols[i])
    # a tiny green planet that is about to be swallowed, with a tail of its own crumbs behind it
    trail = [(2.45 * math.sin(a), 2.45 * math.cos(a), 4.2) for a in np.linspace(0.6, 1.7, 7)]
    g.tube(trail, [0.24, 0.21, 0.18, 0.15, 0.12, 0.1, 0.08], "Orbit4_planet", "2FA8D8", flat=True)
    g.ball(trail[0], 0.46, "Orbit4_planet", "3FC46A")
    g.fill(g.pick("Orbit4") & g.near(trail[0], 0.5) & (np.sin(g.z * 9 + g.x * 5) > 0.1), col="2F8FE0")


EGGS = {
    "Common": {"paint": stardust, "high": 5.12, "light": "FFE27A", "fx": ("stardust", "FFF0B4")},
    "Uncommon": {"paint": comet, "high": 5.2, "light": "78DCFF", "fx": ("snow", "BEF0FF")},
    "Rare": {"paint": moon, "high": 5.2, "light": "FFE88C", "fx": ("stardust", "FFF0A0")},
    "Epic": {"paint": nebula, "high": 5.1, "light": "FF78E6", "fx": ("smoke", "E66EFF")},
    "Legendary": {"paint": saturn, "high": 5.0, "light": "FFC86E", "fx": ("stardust", "FFD278"),
                  "orbit": {"Orbit1": {"axis": Egg.axis(16, 25), "hub": (0, 0, 2.25), "turns": 0.08}}},
    "Mythic": {"paint": supernova, "high": 5.3, "light": "FFD278", "fx": ("sparks", "FFDC78"),
               "orbit": {"Orbit1": {"hub": (0, 0, 1.25), "turns": 0.07, "bob": 0.08, "skin": True}, "Orbit2": {"hub": (0, 0, 2.12), "turns": -0.1, "bob": 0.05, "skin": True}}},
    "Secret": {"paint": blackhole, "high": 5.3, "light": "C864FF", "fx": ("embers", "FF963C"),
               "orbit": {"Orbit1": {"hub": (0, 0, 2.75), "turns": 0.12}, "Orbit2": {"hub": (0, 0, 1.95), "turns": 0.09}, "Orbit3": {"hub": (0, 0, 1.25), "turns": 0.06},
                         "Orbit4": {"hub": (0, 0, 4.2), "turns": -0.07, "bob": 0.12}}},
}
