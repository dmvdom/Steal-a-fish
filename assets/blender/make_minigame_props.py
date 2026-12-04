"""Builds every mini-game prop for Steal a Fish as voxel models with their animation clips, saves
assets/blender/MiniGameProps.blend, renders previews and writes src/shared/BlenderProps.luau.

    blender -b -P assets/blender/make_minigame_props.py

Props (front faces -Y, 1 unit = 1 stud):
  GiftChest     reward chest: Idle wobble, Open (shake, squash, lid bursts open, loot + light rise), Opened loop
  TurboFin / SpringShell / BubbleShield / PearlMagnet / InkBomb / StarDouble   power-up pickups
  Coin, Gem, PearlOrb            collectibles
  CrabHost, CrabThief            plaza host (Idle, Cheer) and Keep the Pearl's thieves (Walk, Cheer)
  Podium, Trophy, JumpPad (Idle, Boing), Jelly (Pulse), GiantClam (Breathe), CoralPink, CoralPurple,
  PalmTree, Buoy                 arena pieces and decor
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mglib as L
from mglib import group, key, rest_key, vox, sprite

rng = random.Random(11)
L.reset()

GOLD = (255, 200, 50)
GOLD_D = (215, 150, 30)
WOOD = (165, 98, 48)
WOOD_D = (118, 68, 34)
WOOD_IN = (70, 40, 25)
RED = (230, 55, 70)
PINK = (255, 120, 170)
WHITE = (250, 250, 250)
BLACK = (25, 25, 35)
SILVER = (205, 215, 228)

_slot = [0]


def prop(name):
    """Root empty for a prop, laid out on a grid so the overview render shows them all."""
    i = _slot[0]
    _slot[0] += 1
    x = (i % 6) * 12
    y = (i // 6) * 14
    return L.empty("PROP_" + name, None, (x, y, 0), display=1.0)


# ---------------------------------------------------------------------------
# Gift chest
# ---------------------------------------------------------------------------
def gift_chest():
    root = prop("GiftChest")
    body = group("GiftChest__Body", root)
    lid = group("GiftChest__Lid", body, (0, 1.42, 2.0))
    loot = group("GiftChest__Loot", body, (0, 0, 1.55))
    beam = group("GiftChest__Beam", body, (0, 0, 1.0))
    # body
    vox(body, (0, 0, 1.05), (4.0, 2.8, 1.9), WOOD)
    vox(body, (0, 0, 0.15), (4.2, 3.0, 0.3), WOOD_D)
    vox(body, (0, 0, 1.99), (3.5, 2.3, 0.06), WOOD_IN)
    for z in (0.7, 1.4):
        vox(body, (0, -1.41, z), (3.9, 0.06, 0.1), WOOD_D)
        vox(body, (0, 1.41, z), (3.9, 0.06, 0.1), WOOD_D)
    for x in (-1.25, 1.25):
        vox(body, (x, 0, 1.05), (0.42, 2.9, 1.96), GOLD)
    vox(body, (0, 0, 1.05), (0.62, 2.92, 1.98), RED)
    for sx in (-1, 1):
        for sy in (-1, 1):
            vox(body, (sx * 1.95, sy * 1.35, 1.05), (0.36, 0.36, 2.1), GOLD_D)
    vox(body, (0, -1.5, 1.45), (0.95, 0.22, 0.95), GOLD)
    vox(body, (0, -1.62, 1.4), (0.2, 0.06, 0.38), BLACK)
    # lid (pivot = back top edge)
    for dz, d, h in ((0.4, 2.9, 0.8), (0.97, 2.3, 0.36), (1.28, 1.4, 0.28)):
        vox(lid, (0, -1.42, dz), (4.1, d, h), WOOD)
        for x in (-1.25, 1.25):
            vox(lid, (x, -1.42, dz), (0.44, d + 0.05, h + 0.04), GOLD)
        vox(lid, (0, -1.42, dz), (0.64, d + 0.07, h + 0.06), RED)
    vox(lid, (0, -1.42, 0.97), (4.16, 0.64, 0.4), RED)
    vox(lid, (0, -1.42, 0.4), (4.18, 0.64, 0.84), RED)
    vox(lid, (0, -2.92, 0.25), (0.75, 0.2, 0.5), GOLD)
    # bow
    vox(lid, (-0.62, -1.42, 1.78), (1.05, 0.5, 0.7), PINK, rot=(0, 28, 0))
    vox(lid, (0.62, -1.42, 1.78), (1.05, 0.5, 0.7), PINK, rot=(0, -28, 0))
    vox(lid, (0, -1.42, 1.58), (0.5, 0.6, 0.5), RED)
    vox(lid, (-0.35, -1.42, 1.2), (0.3, 0.45, 0.55), PINK, rot=(0, -20, 0))
    vox(lid, (0.35, -1.42, 1.2), (0.3, 0.45, 0.55), PINK, rot=(0, 20, 0))
    # loot inside
    for i in range(9):
        a = i / 9 * math.tau
        vox(loot, (math.cos(a) * 1.1, math.sin(a) * 0.7, 0.1 + (i % 3) * 0.08), (0.55, 0.55, 0.14), GOLD, rot=(0, 0, rng.uniform(0, 90)))
    for c, p in (((255, 80, 170), (-0.9, -0.3, 0.35)), ((60, 220, 255), (0.85, 0.2, 0.4)), ((100, 240, 120), (0.2, 0.5, 0.35))):
        vox(loot, p, (0.5, 0.5, 0.5), c, "glass", rot=(45, 35, 0))
    vox(loot, (0, -0.1, 0.55), (0.75, 0.75, 0.75), (255, 230, 120), "neon", rot=(45, 35, 0))
    # light beam (hidden inside until it opens)
    vox(beam, (0, 0, 0), (2.6, 1.7, 1.4), (255, 235, 140), "neon", alpha=0.55)
    vox(beam, (0, 0, 0), (1.4, 0.9, 1.6), (255, 255, 230), "neon", alpha=0.4)

    rest_key(body, lid, loot, beam)
    # Idle (10-70): gentle hop, lid rattles
    key(body, 10)
    key(lid, 10)
    key(body, 25, off=(0, 0, 0.12), scale=(0.98, 0.98, 1.03))
    key(body, 40, scale=(1.03, 1.03, 0.97))
    key(lid, 34)
    key(lid, 38, rot=(-6, 0, 0))
    key(lid, 42, rot=(0, 0, 0))
    key(lid, 45, rot=(-3, 0, 0))
    key(lid, 48)
    key(body, 70)
    key(lid, 70)
    # Open (100-175): shake harder and harder, squash, BURST
    for g in (body, lid, loot, beam):
        key(g, 100)
    for i, f in enumerate((105, 109, 113, 117, 121)):
        key(body, f, off=(0, 0, 0.05 * i), rot=(0, (6 + i * 2) * (1 if i % 2 == 0 else -1), 0))
    key(lid, 113, rot=(-4, 0, 0))
    key(lid, 117)
    key(lid, 121, rot=(-8, 0, 0))
    key(body, 126, scale=(1.14, 1.14, 0.8))
    key(lid, 126)
    key(loot, 128)
    key(beam, 128)
    key(body, 131, off=(0, 0, 0.45), scale=(0.9, 0.9, 1.18))
    key(lid, 131, rot=(-118, 0, 0))
    key(body, 135, scale=(1.05, 1.05, 0.95))
    key(lid, 135, rot=(-132, 0, 0))
    key(loot, 136, off=(0, 0, 1.6), rot=(0, 0, 50), scale=1.15)
    key(beam, 136, off=(0, 0, 3.6), scale=(1.1, 1.1, 5.0))
    key(body, 140)
    key(lid, 141, rot=(-98, 0, 0))
    key(lid, 147, rot=(-114, 0, 0))
    key(lid, 153, rot=(-106, 0, 0))
    key(loot, 155, off=(0, 0, 1.25), rot=(0, 0, 95))
    key(beam, 160, off=(0, 0, 3.4), scale=(0.85, 0.85, 4.6))
    key(lid, 175, rot=(-108, 0, 0))
    key(loot, 175, off=(0, 0, 1.3), rot=(0, 0, 130))
    key(beam, 175, off=(0, 0, 3.5), scale=(0.95, 0.95, 4.8))
    key(body, 175)
    # Opened (200-240): stays open, loot bobs, light pulses
    key(body, 200)
    key(lid, 200, rot=(-108, 0, 0))
    key(loot, 200, off=(0, 0, 1.3), rot=(0, 0, 130))
    key(beam, 200, off=(0, 0, 3.5), scale=(0.95, 0.95, 4.8))
    key(loot, 220, off=(0, 0, 1.55), rot=(0, 0, 175))
    key(beam, 220, off=(0, 0, 3.5), scale=(0.8, 0.8, 4.5))
    key(lid, 220, rot=(-104, 0, 0))
    key(body, 240)
    key(lid, 240, rot=(-108, 0, 0))
    key(loot, 240, off=(0, 0, 1.3), rot=(0, 0, 220))
    key(beam, 240, off=(0, 0, 3.5), scale=(0.95, 0.95, 4.8))
    L.declare_clips(root, [("Idle", 10, 70, True), ("Open", 100, 175, False), ("Opened", 200, 240, True)])


# ---------------------------------------------------------------------------
# Power-ups (centred on their origin; the game floats them over a glowing ring)
# ---------------------------------------------------------------------------
def spin_bob(root, g, start, frames=60, bob=0.3, extra=None):
    key(g, start)
    key(g, start + frames // 4, off=(0, 0, bob), rot=(0, 0, 90))
    key(g, start + frames // 2, rot=(0, 0, 180))
    key(g, start + 3 * frames // 4, off=(0, 0, -bob), rot=(0, 0, 270))
    key(g, start + frames, rot=(0, 0, 360))
    L.linear(g, start, start + frames)


def turbo_fin():
    root = prop("TurboFin")
    g = group("TurboFin__Spin", root)
    pal = {"B": (40, 120, 235), "L": (120, 200, 255), "W": WHITE}
    sprite(g, [
        "....L.....",
        "...LB.....",
        "...LBB....",
        "..LBBB....",
        "..LBBBB...",
        ".LBBBBB...",
        ".LBBBBBB..",
        "LBBBBBBBB.",
        "LBBBBBBBBB",
        "WWWWWWWWWW",
    ], pal, 0.3, 0.7, origin=(-1.5, 0, -1.5))
    sprite(g, ["..YY", ".YY.", "YYYY", ".YY.", "YY.."], {"Y": (255, 230, 40)}, 0.25, 0.2, origin=(-0.35, -0.42, -0.6), kind_of={"Y": "neon"})
    sprite(g, ["..YY", ".YY.", "YYYY", ".YY.", "YY.."], {"Y": (255, 230, 40)}, 0.25, 0.2, origin=(-0.35, 0.42, -0.6), kind_of={"Y": "neon"})
    rest_key(g)
    spin_bob(root, g, 10)
    L.declare_clips(root, [("Idle", 10, 70, True)])


def spring_shell():
    root = prop("SpringShell")
    spring = group("SpringShell__Spring", root, (0, 0, -1.5))
    shell = group("SpringShell__Shell", root, (0, 0, 0.1))
    for i in range(6):
        vox(spring, (0, 0, 0.12 + i * 0.27), (0.16, 1.5, 1.5), SILVER if i % 2 == 0 else (120, 130, 145), "metal", "cyl", rot=(0, 90, 0))
    vox(spring, (0, 0, -0.05), (1.8, 1.8, 0.2), (60, 70, 90))
    cols = [(60, 200, 150), (120, 235, 180)]
    for i in range(6):
        s = 1.7 - i * 0.26
        vox(shell, (0.05 * i, -0.02 * i, 0.2 + i * 0.3), (s, s, 0.34), cols[i % 2], rot=(0, 0, i * 22))
    vox(shell, (0, 0, 2.05), (0.25, 0.25, 0.3), (255, 240, 200))
    for sx in (-0.35, 0.35):
        vox(shell, (sx, -0.85, 0.45), (0.3, 0.12, 0.3), WHITE)
        vox(shell, (sx, -0.92, 0.42), (0.14, 0.06, 0.16), BLACK)
    rest_key(spring, shell)
    s0 = 10
    key(spring, s0)
    key(shell, s0)
    key(spring, s0 + 10, scale=(1.08, 1.08, 0.5))
    key(shell, s0 + 10, off=(0, 0, -0.8), scale=(1.2, 1.2, 0.8))
    key(spring, s0 + 15, scale=(0.95, 0.95, 1.3))
    key(shell, s0 + 15, off=(0, 0, 0.9), scale=(0.88, 0.88, 1.18), rot=(0, 0, 25))
    key(spring, s0 + 22)
    key(shell, s0 + 22, off=(0, 0, 0.15), rot=(0, 0, 10))
    key(spring, s0 + 36)
    key(shell, s0 + 36)
    L.declare_clips(root, [("Idle", s0, s0 + 36, True)])


def bubble_shield():
    root = prop("BubbleShield")
    bub = group("BubbleShield__Bubble", root)
    emb = group("BubbleShield__Emblem", root)
    vox(bub, (0, 0, 0), 3.0, (140, 225, 255), "glass", "ball", alpha=0.45)
    vox(bub, (-0.6, -1.05, 0.75), 0.45, WHITE, "neon", "ball", alpha=0.3)
    sprite(emb, [
        ".GGGGG.",
        "GBBBBBG",
        "GBBWBBG",
        "GBWWWBG",
        ".GBWBG.",
        "..GBG..",
        "...G...",
    ], {"G": GOLD, "B": (40, 110, 235), "W": WHITE}, 0.22, 0.25, origin=(-0.77, 0, -0.77))
    rest_key(bub, emb)
    s0 = 10
    key(bub, s0)
    key(bub, s0 + 12, scale=(1.08, 1.08, 0.92))
    key(bub, s0 + 24)
    key(bub, s0 + 36, scale=(0.93, 0.93, 1.08))
    key(bub, s0 + 48)
    key(emb, s0)
    key(emb, s0 + 48, rot=(0, 0, 360))
    L.linear(emb, s0, s0 + 48)
    L.declare_clips(root, [("Idle", s0, s0 + 48, True)])


def pearl_magnet():
    root = prop("PearlMagnet")
    mag = group("PearlMagnet__Magnet", root, (0, 0, -0.4))
    pearl = group("PearlMagnet__Pearl", root, (0, 0, 1.4))
    sprite(mag, [
        "SS....SS",
        "SS....SS",
        "RR....RR",
        "RR....RR",
        "RR....RR",
        ".RR..RR.",
        ".RRRRRR.",
        "..RRRR..",
    ], {"S": SILVER, "R": (235, 45, 50)}, 0.3, 0.7, origin=(-1.2, 0, -1.2), kind_of={"S": "metal"})
    vox(pearl, (0, 0, 0), 0.8, (255, 250, 235), "plastic", "ball")
    vox(pearl, (0.95, 0, -0.1), (0.12, 0.12, 0.5), (120, 230, 255), "neon")
    vox(pearl, (-0.95, 0, -0.1), (0.12, 0.12, 0.5), (120, 230, 255), "neon")
    rest_key(mag, pearl)
    s0 = 10
    key(mag, s0)
    key(mag, s0 + 15, rot=(0, 14, 0), off=(0, 0, 0.15))
    key(mag, s0 + 30)
    key(mag, s0 + 45, rot=(0, -14, 0), off=(0, 0, 0.15))
    key(mag, s0 + 60)
    key(pearl, s0)
    key(pearl, s0 + 15, off=(0, 0, 0.3), scale=1.2)
    key(pearl, s0 + 30)
    key(pearl, s0 + 45, off=(0, 0, 0.3), scale=1.2)
    key(pearl, s0 + 60)
    L.declare_clips(root, [("Idle", s0, s0 + 60, True)])


def ink_bomb():
    root = prop("InkBomb")
    bomb = group("InkBomb__Bomb", root)
    spark = group("InkBomb__Spark", bomb, (0.3, 0, 1.75))
    INK = (70, 35, 105)
    vox(bomb, (0, 0, 0), 2.3, INK, "plastic", "ball")
    vox(bomb, (-0.45, -0.8, 0.6), 0.45, (150, 110, 190), "plastic", "ball")
    for sx in (-0.42, 0.42):
        vox(bomb, (sx, -1.0, 0.15), 0.55, WHITE, "plastic", "ball")
        vox(bomb, (sx * 0.9, -1.25, 0.12), 0.25, BLACK, "plastic", "ball")
    vox(bomb, (0, -1.08, -0.35), (0.5, 0.15, 0.15), (40, 15, 60))
    for i in range(5):
        a = i / 5 * math.tau
        vox(bomb, (math.cos(a) * 0.75, math.sin(a) * 0.75, -1.15), (0.35, 0.35, 0.6), INK, rot=(0, 0, math.degrees(a)))
    vox(bomb, (0.15, 0, 1.3), (0.3, 0.3, 0.45), (120, 80, 50), rot=(0, 20, 0))
    vox(spark, (0, 0, 0), 0.45, (255, 150, 40), "neon", "ball")
    for d in ((0.3, 0, 0.2), (-0.25, 0.1, 0.25), (0, -0.3, 0.15)):
        vox(spark, d, (0.14, 0.14, 0.14), (255, 240, 90), "neon")
    rest_key(bomb, spark)
    s0 = 10
    key(bomb, s0)
    key(bomb, s0 + 8, scale=(1.08, 1.08, 0.92), rot=(0, 0, 8))
    key(bomb, s0 + 16, scale=(0.95, 0.95, 1.06), rot=(0, 0, -6))
    key(bomb, s0 + 24, rot=(0, 0, 4))
    key(bomb, s0 + 32)
    for i, f in enumerate(range(s0, s0 + 33, 4)):
        key(spark, f, scale=(1.6 if i % 2 else 0.8), rot=(0, 0, i * 40))
    L.declare_clips(root, [("Idle", s0, s0 + 32, True)])


def star_double():
    root = prop("StarDouble")
    star = group("StarDouble__Star", root)
    sprite(star, [
        "....Y....",
        "....Y....",
        "...YYY...",
        "YYYYYYYYY",
        ".YYYOYYY.",
        "..YYYYY..",
        "..YY.YY..",
        ".YY...YY.",
        ".Y.....Y.",
    ], {"Y": (255, 210, 40), "O": (255, 140, 30)}, 0.32, 0.6, origin=(-1.44, 0, -1.44))
    sprite(star, ["W.W.WW", ".W....W", "W.W.WW.", "....W..", "....WWW"], {"W": WHITE}, 0.14, 0.2, origin=(-0.5, -0.38, -0.35), kind_of={"W": "neon"})
    rest_key(star)
    s0 = 10
    key(star, s0)
    key(star, s0 + 15, rot=(0, 0, 90), scale=1.12, off=(0, 0, 0.25))
    key(star, s0 + 30, rot=(0, 0, 180))
    key(star, s0 + 45, rot=(0, 0, 270), scale=1.12, off=(0, 0, 0.25))
    key(star, s0 + 60, rot=(0, 0, 360))
    L.linear(star, s0, s0 + 60)
    L.declare_clips(root, [("Idle", s0, s0 + 60, True)])


# ---------------------------------------------------------------------------
# Collectibles
# ---------------------------------------------------------------------------
def coin():
    root = prop("Coin")
    g = group("Coin__Coin", root)
    vox(g, (0, 0, 0), (0.32, 1.9, 1.9), GOLD, "plastic", "cyl", rot=(0, 0, 90))
    vox(g, (0, 0, 0), (0.38, 1.4, 1.4), (255, 225, 110), "plastic", "cyl", rot=(0, 0, 90))
    vox(g, (0, 0, 0), (0.75, 0.42, 0.25), GOLD_D)
    vox(g, (0, 0, 0), (0.25, 0.42, 0.75), GOLD_D)
    rest_key(g)
    spin_bob(root, g, 10, frames=40, bob=0.2)
    L.declare_clips(root, [("Idle", 10, 50, True)])


def gem():
    root = prop("Gem")
    g = group("Gem__Gem", root)
    GEM = (80, 225, 255)
    for z, s, h in ((0.55, 0.9, 0.3), (0.25, 1.4, 0.35), (-0.1, 1.15, 0.35), (-0.42, 0.75, 0.3), (-0.68, 0.32, 0.25)):
        vox(g, (0, 0, z), (s, s, h), GEM, "glass", rot=(0, 0, 45), alpha=0.9)
    vox(g, (-0.2, -0.35, 0.5), (0.22, 0.22, 0.22), WHITE, "neon", rot=(0, 0, 45))
    rest_key(g)
    spin_bob(root, g, 10, frames=50, bob=0.25)
    L.declare_clips(root, [("Idle", 10, 60, True)])


def seashell():
    """Rare Seashell pickup found in the sea (2026-12-04): a coral-and-cream scallop with a pearl."""
    root = prop("Seashell")
    g = group("Seashell__Shell", root)
    PINK, CREAM_S, DEEP = (255, 150, 140), (255, 228, 200), (230, 105, 120)
    ribs = 9
    for i in range(ribs):
        a = -64 + i * (128 / (ribs - 1))
        r = math.radians(a)
        length = 1.55 - abs(a) / 64 * 0.35
        c = PINK if i % 2 == 0 else CREAM_S
        vox(g, (math.sin(r) * length / 2, 0, -0.55 + math.cos(r) * length / 2), (0.36, 0.34, length), c, rot=(0, a, 0))
        # ridge tip: a darker cap on every pink rib
        if i % 2 == 0:
            vox(g, (math.sin(r) * (length - 0.05), -0.06, -0.55 + math.cos(r) * (length - 0.05)), (0.3, 0.3, 0.18), DEEP, rot=(0, a, 0))
    vox(g, (0, 0, -0.62), (0.95, 0.4, 0.3), DEEP)  # hinge
    vox(g, (-0.55, 0, -0.62), (0.32, 0.32, 0.26), PINK)  # ears
    vox(g, (0.55, 0, -0.62), (0.32, 0.32, 0.26), PINK)
    vox(g, (0, -0.32, -0.15), 0.5, (255, 250, 240), "neon", "ball")  # pearl
    vox(g, (-0.08, -0.5, -0.05), 0.14, WHITE, "neon", "ball")
    rest_key(g)
    spin_bob(root, g, 10, frames=70, bob=0.3)
    L.declare_clips(root, [("Idle", 10, 80, True)])


def pearl_orb():
    root = prop("PearlOrb")
    p = group("PearlOrb__Pearl", root)
    sp = group("PearlOrb__Sparkles", root)
    vox(p, (0, 0, 0), 2.6, (255, 250, 238), "plastic", "ball")
    vox(p, (-0.55, -0.85, 0.55), 0.5, WHITE, "neon", "ball", alpha=0.2)
    for i in range(4):
        a = i / 4 * math.tau
        vox(sp, (math.cos(a) * 1.9, math.sin(a) * 1.9, 0.3 * (1 if i % 2 else -1)), (0.3, 0.3, 0.3), (255, 240, 160), "neon", rot=(45, 45, 0))
    rest_key(p, sp)
    s0 = 10
    key(sp, s0)
    key(sp, s0 + 45, rot=(0, 0, 360))
    L.linear(sp, s0, s0 + 45)
    key(p, s0)
    key(p, s0 + 22, scale=1.06)
    key(p, s0 + 45)
    L.declare_clips(root, [("Idle", s0, s0 + 45, True)])


# ---------------------------------------------------------------------------
# Crabs
# ---------------------------------------------------------------------------
def crab(name, shell, belly, extra):
    root = prop(name)
    body = group(f"{name}__Body", root)
    legs_l = group(f"{name}__LegsL", body, (1.7, 0, 2.0))
    legs_r = group(f"{name}__LegsR", body, (-1.7, 0, 2.0))
    claw_l = group(f"{name}__ClawL", body, (2.0, -0.7, 2.8))
    claw_r = group(f"{name}__ClawR", body, (-2.0, -0.7, 2.8))
    eye_l = group(f"{name}__EyeL", body, (0.85, -0.7, 3.9))
    eye_r = group(f"{name}__EyeR", body, (-0.85, -0.7, 3.9))
    dark = tuple(int(c * 0.8) for c in shell)
    vox(body, (0, 0, 2.7), (4.2, 3.0, 1.8), shell)
    vox(body, (0, 0.1, 3.8), (3.5, 2.5, 0.5), dark)
    vox(body, (0, 0.1, 4.12), (2.4, 1.6, 0.2), dark)
    vox(body, (0, -1.52, 2.55), (3.7, 0.12, 1.2), belly)
    vox(body, (0, -1.62, 2.25), (1.1, 0.08, 0.18), (90, 20, 25))
    vox(body, (-0.5, -1.62, 2.38), (0.18, 0.08, 0.18), (90, 20, 25))
    vox(body, (0.5, -1.62, 2.38), (0.18, 0.08, 0.18), (90, 20, 25))
    for side, g in ((1, legs_l), (-1, legs_r)):
        for i, y in enumerate((-0.9, 0.0, 0.9)):
            vox(g, (side * 0.75, y, -0.35), (1.7, 0.38, 0.38), shell, rot=(0, side * 38, 0))
            vox(g, (side * 1.55, y, -1.35), (0.38, 0.38, 1.2), dark)
    for side, g in ((1, claw_l), (-1, claw_r)):
        vox(g, (side * 0.6, -0.2, 0.45), (1.5, 0.75, 0.75), shell, rot=(0, -side * 40, 0))
        vox(g, (side * 1.35, -0.55, 1.45), (1.55, 1.3, 1.25), shell)
        vox(g, (side * 1.35, -0.55, 2.28), (1.35, 1.1, 0.5), belly)
        vox(g, (side * 1.35, -1.22, 1.75), (0.9, 0.06, 0.18), (90, 20, 25))
    for g in (eye_l, eye_r):
        vox(g, (0, 0, 0.55), (0.32, 0.32, 1.1), shell)
        vox(g, (0, 0, 1.3), 0.85, WHITE, "plastic", "ball")
        vox(g, (0, -0.38, 1.33), (0.32, 0.12, 0.36), BLACK)
    extra(body, eye_l, eye_r)
    rest_key(body, legs_l, legs_r, claw_l, claw_r, eye_l, eye_r)
    return root, body, legs_l, legs_r, claw_l, claw_r, eye_l, eye_r


def host_extra(body, eye_l, eye_r):
    vox(body, (0, -1.62, 1.75), (0.55, 0.12, 0.5), BLACK)
    vox(body, (-0.4, -1.6, 1.75), (0.5, 0.1, 0.6), BLACK, rot=(0, 25, 0))
    vox(body, (0.4, -1.6, 1.75), (0.5, 0.1, 0.6), BLACK, rot=(0, -25, 0))
    # referee whistle + medal
    vox(body, (0.9, -1.62, 3.05), (0.5, 0.1, 0.5), GOLD, "metal", "ball")
    # a little sailor cap
    vox(body, (0, 0.5, 4.35), (1.2, 1.4, 0.35), WHITE)
    vox(body, (0, 0.5, 4.6), (0.9, 1.1, 0.25), (40, 80, 170))


def thief_extra(body, eye_l, eye_r):
    for g in (eye_l, eye_r):
        vox(g, (0, -0.25, 1.33), (0.95, 0.5, 0.3), BLACK)
    vox(body, (0, 0.4, 3.0), (1.6, 1.0, 1.6), (120, 90, 60), rot=(0, 0, 8))
    vox(body, (0, 0.4, 3.85), (0.5, 0.5, 0.25), (90, 60, 40))


def crabs():
    root, body, ll, lr, cl, cr, el, er = crab("CrabHost", (230, 70, 50), (255, 150, 110), host_extra)
    s0 = 10  # Idle 10-70
    for g in (body, ll, lr, cl, cr, el, er):
        key(g, s0)
        key(g, s0 + 60)
    key(body, s0 + 30, off=(0, 0, 0.15), scale=(1.02, 1.02, 0.98))
    key(cr, s0 + 12, rot=(0, -25, 0))
    key(cr, s0 + 16)
    key(cr, s0 + 20, rot=(0, -25, 0))
    key(cr, s0 + 24)
    key(el, s0 + 20, rot=(0, 0, 18))
    key(er, s0 + 22, rot=(0, 0, 14))
    key(el, s0 + 42, rot=(0, 0, -12))
    key(er, s0 + 44, rot=(0, 0, -16))
    s1 = 100  # Cheer 100-124
    for g in (body, ll, lr, cl, cr, el, er):
        key(g, s1)
        key(g, s1 + 24)
    key(body, s1 + 6, scale=(1.08, 1.08, 0.88))
    key(body, s1 + 12, off=(0, 0, 0.9), scale=(0.95, 0.95, 1.08))
    key(body, s1 + 18, scale=(1.04, 1.04, 0.96))
    key(cl, s1 + 12, rot=(0, -55, 15))
    key(cr, s1 + 12, rot=(0, 55, -15))
    key(cl, s1 + 18, rot=(0, -35, 0))
    key(cr, s1 + 18, rot=(0, 35, 0))
    key(el, s1 + 12, rot=(0, 15, 0))
    key(er, s1 + 12, rot=(0, -15, 0))
    L.declare_clips(root, [("Idle", s0, s0 + 60, True), ("Cheer", s1, s1 + 24, True)])

    root, body, ll, lr, cl, cr, el, er = crab("CrabThief", (90, 80, 200), (170, 160, 255), thief_extra)
    s0 = 10  # Walk 10-26 (skittering)
    for g in (body, ll, lr, cl, cr, el, er):
        key(g, s0)
        key(g, s0 + 16)
    key(ll, s0 + 4, rot=(22, 0, 0))
    key(lr, s0 + 4, rot=(-22, 0, 0))
    key(ll, s0 + 12, rot=(-22, 0, 0))
    key(lr, s0 + 12, rot=(22, 0, 0))
    key(body, s0 + 4, off=(0, 0, 0.2), rot=(0, 4, 0))
    key(body, s0 + 8)
    key(body, s0 + 12, off=(0, 0, 0.2), rot=(0, -4, 0))
    key(cl, s0 + 8, rot=(10, -10, 0))
    key(cr, s0 + 8, rot=(-10, 10, 0))
    s1 = 100  # Cheer 100-120 (taunt with the pearl)
    for g in (body, ll, lr, cl, cr, el, er):
        key(g, s1)
        key(g, s1 + 20)
    key(cl, s1 + 5, rot=(0, -40, 0))
    key(cr, s1 + 5, rot=(0, 40, 0))
    key(cl, s1 + 10)
    key(cr, s1 + 10)
    key(cl, s1 + 15, rot=(0, -40, 0))
    key(cr, s1 + 15, rot=(0, 40, 0))
    key(body, s1 + 10, off=(0, 0, 0.5))
    key(el, s1 + 10, rot=(0, 0, 25))
    key(er, s1 + 10, rot=(0, 0, -25))
    L.declare_clips(root, [("Walk", s0, s0 + 16, True), ("Cheer", s1, s1 + 20, True)])


# ---------------------------------------------------------------------------
# Arena pieces
# ---------------------------------------------------------------------------
DIGITS = {
    "1": [".W.", "WW.", ".W.", ".W.", "WWW"],
    "2": ["WWW", "..W", "WWW", "W..", "WWW"],
    "3": ["WWW", "..W", ".WW", "..W", "WWW"],
}


def podium():
    root = prop("Podium")
    g = group("Podium__Blocks", root)
    for x, h, trim, d in ((0, 4.5, GOLD, "1"), (-6.2, 3.0, SILVER, "2"), (6.2, 2.0, (210, 135, 70), "3")):
        vox(g, (x, 0, h / 2), (6, 6, h), (240, 245, 255))
        vox(g, (x, 0, h + 0.15), (6.2, 6.2, 0.3), trim, "metal" if trim != GOLD else "plastic")
        vox(g, (x, -3.02, h - 0.4), (6.0, 0.08, 0.35), trim)
        sprite(g, DIGITS[d], {"W": trim}, 0.32, 0.15, origin=(x - 0.48, -3.08, h / 2 - 0.8))
    vox(g, (0, 0, 0.12), (19, 7.5, 0.24), (60, 90, 150))
    rest_key(g)
    L.declare_clips(root, [])


def trophy():
    root = prop("Trophy")
    g = group("Trophy__Cup", root)
    vox(g, (0, 0, 0.2), (1.8, 1.8, 0.4), (90, 60, 40))
    vox(g, (0, 0, 0.55), (1.3, 1.3, 0.3), GOLD_D)
    vox(g, (0, 0, 1.1), (0.45, 0.45, 0.8), GOLD)
    vox(g, (0, 0, 1.65), (1.3, 1.3, 0.35), GOLD)
    vox(g, (0, 0, 2.15), (1.8, 1.8, 0.65), GOLD)
    vox(g, (0, 0, 2.75), (2.1, 2.1, 0.55), GOLD)
    vox(g, (0, 0, 3.0), (1.7, 1.7, 0.08), GOLD_D)
    for s in (-1, 1):
        vox(g, (s * 1.25, 0, 2.5), (0.3, 0.35, 0.9), GOLD)
        vox(g, (s * 1.05, 0, 2.95), (0.45, 0.35, 0.25), GOLD)
        vox(g, (s * 1.05, 0, 2.05), (0.45, 0.35, 0.25), GOLD)
    sprite(g, ["..W..", ".WWW.", "WWWWW", ".W.W."], {"W": (255, 255, 200)}, 0.18, 0.1, origin=(-0.45, -1.07, 2.1), kind_of={"W": "neon"})
    rest_key(g)
    s0 = 10
    key(g, s0)
    key(g, s0 + 60, rot=(0, 0, 180), off=(0, 0, 0.3))
    key(g, s0 + 120, rot=(0, 0, 360))
    L.linear(g, s0, s0 + 120)
    L.declare_clips(root, [("Idle", s0, s0 + 120, True)])


def jump_pad():
    root = prop("JumpPad")
    base = group("JumpPad__Base", root)
    spring = group("JumpPad__Spring", root, (0, 0, 0.6))
    top = group("JumpPad__Top", root, (0, 0, 1.25))
    vox(base, (0, 0, 0.3), (5.2, 5.2, 0.6), (50, 60, 85))
    for i in range(12):
        a = i / 12 * math.tau
        c = (255, 210, 40) if i % 2 == 0 else BLACK
        vox(base, (math.cos(a) * 2.45, math.sin(a) * 2.45, 0.62), (0.3, 1.3, 0.08), c, rot=(0, 0, math.degrees(a)))
    for i in range(3):
        vox(spring, (0, 0, 0.1 + i * 0.2), (0.12, 2.6, 2.6), SILVER if i % 2 == 0 else (110, 120, 135), "metal", "cyl", rot=(0, 90, 0))
    vox(top, (0, 0, 0), (4.6, 4.6, 0.4), (60, 230, 120))
    vox(top, (0, 0, 0.21), (4.0, 4.0, 0.04), (120, 255, 170), "neon", alpha=0.6)
    sprite(top, ["..W..", ".WWW.", "WWWWW", ".WWW.", ".WWW."], {"W": WHITE}, 0.55, 0.06, origin=(-1.375, -1.375, 0.2), flat=True)
    rest_key(base, spring, top)
    s0 = 10  # Idle pulse
    key(top, s0)
    key(top, s0 + 20, off=(0, 0, 0.12))
    key(top, s0 + 40)
    key(spring, s0)
    key(spring, s0 + 20, scale=(1, 1, 1.2))
    key(spring, s0 + 40)
    s1 = 100  # Boing
    key(top, s1)
    key(spring, s1)
    key(top, s1 + 3, off=(0, 0, -0.35), scale=(1.1, 1.1, 1))
    key(spring, s1 + 3, scale=(1.05, 1.05, 0.4))
    key(top, s1 + 6, off=(0, 0, 1.6), scale=(0.92, 0.92, 1))
    key(spring, s1 + 6, scale=(0.9, 0.9, 3.6))
    key(top, s1 + 11, off=(0, 0, -0.15))
    key(spring, s1 + 11, scale=(1, 1, 0.8))
    key(top, s1 + 16)
    key(spring, s1 + 16)
    L.declare_clips(root, [("Idle", s0, s0 + 40, True), ("Boing", s1, s1 + 16, False)])


def jelly():
    root = prop("Jelly")
    bell = group("Jelly__Bell", root, (0, 0, 2.2))
    tent = group("Jelly__Tentacles", root, (0, 0, 1.5))
    J = (255, 120, 220)
    vox(bell, (0, 0, 0), (3.0, 3.0, 1.0), J, "glass", alpha=0.6)
    vox(bell, (0, 0, 0.7), (2.2, 2.2, 0.6), J, "glass", alpha=0.6)
    vox(bell, (0, 0, 1.1), (1.2, 1.2, 0.3), J, "glass", alpha=0.6)
    vox(bell, (0, 0, 0.2), (1.6, 1.6, 0.9), (255, 200, 245), "neon", alpha=0.3)
    for sx in (-0.5, 0.5):
        vox(bell, (sx, -1.52, 0.2), (0.3, 0.08, 0.3), BLACK)
    for i in range(6):
        a = i / 6 * math.tau
        vox(tent, (math.cos(a) * 0.9, math.sin(a) * 0.9, -0.9), (0.22, 0.22, 2.0), (255, 170, 235), "neon", alpha=0.25)
    rest_key(bell, tent)
    s0 = 10
    key(bell, s0)
    key(tent, s0)
    key(bell, s0 + 12, scale=(1.18, 1.18, 0.78), off=(0, 0, -0.15))
    key(tent, s0 + 12, scale=(1.25, 1.25, 0.85))
    key(bell, s0 + 20, scale=(0.9, 0.9, 1.12), off=(0, 0, 0.35))
    key(tent, s0 + 20, scale=(0.85, 0.85, 1.12), rot=(0, 0, 10))
    key(bell, s0 + 40)
    key(tent, s0 + 40)
    L.declare_clips(root, [("Pulse", s0, s0 + 40, True)])


def giant_clam():
    root = prop("GiantClam")
    bot = group("GiantClam__Bottom", root)
    top = group("GiantClam__Top", root, (0, 4.0, 2.4))
    pearl = group("GiantClam__Pearl", root, (0, -0.5, 3.4))
    SH = (200, 150, 230)
    SH2 = (230, 190, 250)
    for i in range(7):
        x = -5.4 + i * 1.8
        h = 2.4 - abs(i - 3) * 0.25
        vox(bot, (x, 0, h / 2), (1.75, 8.0 - abs(i - 3) * 0.6, h), SH if i % 2 == 0 else SH2)
        vox(top, (x, -4.0, 0.2 + (2.2 - abs(i - 3) * 0.25) / 2), (1.75, 8.0 - abs(i - 3) * 0.6, 2.2 - abs(i - 3) * 0.25), SH2 if i % 2 == 0 else SH)
    vox(bot, (0, 0, 2.3), (11, 6.8, 0.3), (255, 210, 225))
    vox(pearl, (0, 0, 0), 3.0, (255, 252, 240), "neon", "ball", alpha=0.95)
    rest_key(bot, top, pearl)
    s0 = 10
    key(top, s0, rot=(-38, 0, 0))
    key(top, s0 + 60, rot=(-24, 0, 0))
    key(top, s0 + 120, rot=(-38, 0, 0))
    key(pearl, s0)
    key(pearl, s0 + 60, off=(0, 0, 0.4), scale=1.06)
    key(pearl, s0 + 120)
    L.declare_clips(root, [("Breathe", s0, s0 + 120, True)])


def coral(name, c1, c2):
    root = prop(name)
    g = group(f"{name}__Sway", root)
    vox(g, (0, 0, 1.5), (1.4, 1.4, 3.0), c1)
    branches = [((1.1, 0, 3.6), (1.0, 1.0, 2.6), 22), ((-1.0, 0.3, 3.2), (1.0, 1.0, 2.2), -25), ((0.1, -0.9, 4.4), (0.9, 0.9, 2.4), 0), ((-0.3, 0.8, 5.0), (0.8, 0.8, 2.0), 10)]
    for p, s, a in branches:
        vox(g, p, s, c1, rot=(0, a, 0))
        vox(g, (p[0] + math.sin(math.radians(a)) * s[2] * 0.55, p[1], p[2] + s[2] * 0.55), (s[0] * 1.15, s[1] * 1.15, s[0] * 1.15), c2)
    vox(g, (0, 0, 3.2), (1.6, 1.6, 0.6), c2)
    rest_key(g)
    s0 = 10
    key(g, s0)
    key(g, s0 + 45, rot=(3, -2, 0))
    key(g, s0 + 90, rot=(-2, 3, 0))
    key(g, s0 + 135)
    L.declare_clips(root, [("Idle", s0, s0 + 135, True)])


def palm():
    root = prop("PalmTree")
    trunk = group("PalmTree__Trunk", root)
    leaves = group("PalmTree__Leaves", root, (1.4, 0, 12.0))
    for i in range(10):
        t = i / 9
        vox(trunk, (t * t * 1.4, 0, 0.6 + i * 1.18), (1.3 - t * 0.3, 1.3 - t * 0.3, 1.25), (150, 105, 60) if i % 2 == 0 else (125, 85, 50))
    for i in range(7):
        a = i / 7 * 360 + 15
        for k in range(3):
            d = 1.2 + k * 1.5
            vox(leaves, (math.cos(math.radians(a)) * d, math.sin(math.radians(a)) * d, 0.3 - k * k * 0.35), (1.7, 1.2 - k * 0.2, 0.3), (70, 190, 80) if k % 2 == 0 else (95, 215, 95), rot=(0, 18 + k * 14, a))
    for d in ((0.6, 0.4, -0.5), (-0.4, 0.5, -0.6), (0.1, -0.6, -0.55)):
        vox(leaves, d, 0.7, (120, 80, 40), "plastic", "ball")
    rest_key(trunk, leaves)
    s0 = 10
    key(leaves, s0)
    key(leaves, s0 + 50, rot=(4, -3, 6))
    key(leaves, s0 + 100, rot=(-3, 3, -4))
    key(leaves, s0 + 150)
    L.declare_clips(root, [("Idle", s0, s0 + 150, True)])


def buoy():
    root = prop("Buoy")
    g = group("Buoy__Float", root)
    for i in range(4):
        vox(g, (0, 0, 0.5 + i * 0.9), (0.9, 2.6 - i * 0.25, 2.6 - i * 0.25), RED if i % 2 == 0 else WHITE, "plastic", "cyl", rot=(0, 90, 0))
    vox(g, (0, 0, 4.1), (0.4, 0.4, 1.0), (60, 60, 70))
    vox(g, (0, 0, 4.8), 0.6, (255, 230, 80), "neon", "ball")
    rest_key(g)
    s0 = 10
    key(g, s0)
    key(g, s0 + 30, off=(0, 0, 0.4), rot=(5, -3, 0))
    key(g, s0 + 60, rot=(-4, 4, 0))
    key(g, s0 + 90)
    L.declare_clips(root, [("Idle", s0, s0 + 90, True)])


# ---------------------------------------------------------------------------
gift_chest()
turbo_fin()
spring_shell()
bubble_shield()
pearl_magnet()
ink_bomb()
star_double()
coin()
gem()
pearl_orb()
crabs()
seashell()
podium()
trophy()
jump_pad()
jelly()
giant_clam()
coral("CoralPink", (255, 110, 150), (255, 190, 210))
coral("CoralPurple", (150, 90, 220), (210, 170, 255))
palm()
buoy()

bpy = L.bpy
bpy.context.scene.frame_end = 260
blend = os.path.join(L.HERE, "MiniGameProps.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend)
L.export_props(os.path.join(L.GAME, "src", "shared", "BlenderProps.luau"))

# previews: the whole set, then the chest opening frame by frame
prev = os.path.join(L.GAME, "assets", "previews")
os.makedirs(prev, exist_ok=True)
cam = L.setup_render((1600, 1000))
L.aim(cam, (30, 22, 3), (30 - 26, 22 - 70, 34), ortho=78)
L.render(os.path.join(prev, "MiniGameProps.png"), 0)
chest = bpy.data.objects["PROP_GiftChest"]
cx, cy = chest.location.x, chest.location.y
L.setup_render((480, 480))
L.aim(cam, (cx, cy, 2.2), (cx - 5, cy - 11, 6.5), ortho=9)
for i, f in enumerate((100, 117, 126, 131, 135, 141, 155, 175)):
    L.render(os.path.join(prev, f"chest_open_{i}.png"), f)
print("DONE")
