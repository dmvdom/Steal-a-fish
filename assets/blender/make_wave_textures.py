# Draws the two surface-wave textures for the home sea (Waves chat).
#   python assets/blender/make_wave_textures.py
# Writes assets/models/WaveCrest.png (a rolling foam crest with a soft trailing wash, tiles left-right)
# and assets/models/WaveRipple.png (faint shimmer lines, tiles both ways). Sunset Lagoon colours:
# warm white foam, pale aqua shimmer. Image top = the crest's leading (shore-side) edge.
import math
import os
import random

from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "models")
FOAM = (255, 249, 238)
SHIMMER = (214, 246, 248)


def crest():
    W, H = 512, 256
    rnd = random.Random(7)
    img = Image.new("RGBA", (W, H), FOAM + (0,))
    px = img.load()
    for x in range(W):
        t = x / W * 2 * math.pi
        # integer frequencies only, so the edge tiles left-right
        edge = 46 + 14 * math.sin(2 * t + 0.6) + 7 * math.sin(5 * t + 1.9) + 3 * math.sin(11 * t)
        for y in range(H):
            d = y - edge
            if d < -6:
                a = 0.0
            elif d < 0:
                a = (d + 6) / 6 * 0.95  # soft front lip
            elif d < 14:
                a = 0.95  # the bright crest
            else:
                a = 0.95 * math.exp(-(d - 14) / 38)  # wash trailing out to sea
            px[x, y] = FOAM + (int(255 * max(0.0, min(1.0, a))),)
    # foam lace: little holes and blobs in the wash, wrapped so the image still tiles
    lace = Image.new("L", (W, H), 0)
    lp = lace.load()
    for _ in range(900):
        cx, cy, r = rnd.randrange(W), rnd.randrange(70, 200), rnd.uniform(1.5, 5)
        v = rnd.choice((90, 160, 230))
        for dx in range(-6, 7):
            for dy in range(-6, 7):
                if dx * dx + dy * dy <= r * r and 0 <= cy + dy < H:
                    lp[(cx + dx) % W, cy + dy] = v
    lace = lace.filter(ImageFilter.GaussianBlur(1.2))
    lpx = lace.load()
    for x in range(W):
        for y in range(H):
            r, g, b, a = px[x, y]
            extra = lpx[x, y] * (1 - y / H) * 0.55
            px[x, y] = (r, g, b, int(min(255, a * 0.85 + extra)))
    img.save(os.path.join(OUT, "WaveCrest.png"))


def ripple():
    S = 256
    img = Image.new("RGBA", (S, S), SHIMMER + (0,))
    px = img.load()
    for x in range(S):
        u = x / S * 2 * math.pi
        for y in range(S):
            v = y / S * 2 * math.pi
            # bands across the image (shore direction = vertical), wobbling sideways; all whole-number
            # frequencies so it tiles both ways
            s = math.sin(3 * v + 0.55 * math.sin(2 * u + 0.7) + 0.2 * math.sin(3 * u + v))
            # broken into short glints rather than unbroken lines
            gap = 0.5 + 0.5 * math.sin(5 * u + 2 * math.sin(v) + 1.3)
            a = max(0.0, s) ** 10 * 0.6 * gap ** 1.5
            px[x, y] = SHIMMER + (int(255 * a),)
    img = img.filter(ImageFilter.GaussianBlur(0.8))
    img.save(os.path.join(OUT, "WaveRipple.png"))


crest()
ripple()
print("wrote WaveCrest.png, WaveRipple.png")
