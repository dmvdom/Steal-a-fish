# Store art: puts the cut-outs from render_actors.py together into the 1920x1080 thumbnails.
#   python assets/store/make_thumbs.py            -> assets/store/Thumbnail_6_Megalodon.png, Thumbnail_7_Hatch.png, Thumbnail_8_Kraken.png
import math, os, random
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1920, 1080
FONT = "C:/Windows/Fonts/seguibl.ttf"


def gradient(stops):
    y = np.linspace(0, 1, H)
    pos = [s[0] for s in stops]
    rows = np.stack([np.interp(y, pos, [s[1][k] for s in stops]) for k in range(3)], 1)
    return Image.fromarray(np.repeat(rows[:, None, :], W, 1).astype(np.uint8))


def radial(cx, cy, r, colour, power=1.6):
    y, x = np.mgrid[0:H, 0:W]
    k = np.clip(1 - np.hypot(x - cx, y - cy) / r, 0, 1) ** power
    return Image.fromarray((k[..., None] * np.array(colour)).clip(0, 255).astype(np.uint8))


def burst(cx, cy, n, colour, inner=0.0, seed=1, strength=0.5):
    """comic rays round a point"""
    rnd = random.Random(seed)
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    for i in range(n):
        a = (i + rnd.uniform(-0.2, 0.2)) / n * math.tau
        w = math.tau / n * rnd.uniform(0.18, 0.32)
        d.polygon([(cx + math.cos(a) * inner, cy + math.sin(a) * inner), (cx + math.cos(a - w) * 2600, cy + math.sin(a - w) * 2600), (cx + math.cos(a + w) * 2600, cy + math.sin(a + w) * 2600)], fill=int(255 * strength))
    im = im.filter(ImageFilter.GaussianBlur(3))
    return Image.composite(Image.new("RGB", (W, H), colour), Image.new("RGB", (W, H)), im)


def shafts(colour, seed, strength=0.35):
    rnd = random.Random(seed)
    im = Image.new("L", (W, H), 0)
    for _ in range(9):
        t = Image.new("L", (W, H), 0)
        x, w = rnd.uniform(-100, W), rnd.uniform(30, 110)
        lean = (x - W / 2) * 0.7
        ImageDraw.Draw(t).polygon([(x, -20), (x + w, -20), (x + w * 2.6 + lean, H), (x - w + lean, H)], fill=int(255 * strength * rnd.uniform(0.4, 1)))
        im = ImageChops.lighter(im, t.filter(ImageFilter.GaussianBlur(16)))
    fade = Image.fromarray(np.repeat(np.linspace(255, 20, H)[:, None], W, 1).astype(np.uint8))
    return Image.composite(Image.new("RGB", (W, H), colour), Image.new("RGB", (W, H)), ImageChops.multiply(im, fade))


def add(img, layer):
    return ImageChops.screen(img, layer)


def reef(img, colours, seed, height=150):
    """pixel coral and rocks along the bottom, in blocks like the fish"""
    rnd = random.Random(seed)
    d = ImageDraw.Draw(img)
    for row, (c, up, b) in enumerate(colours):
        x = -20
        while x < W + 20:
            edge = abs(x - W / 2) / (W / 2)
            h = int(height * up * (0.25 + 0.9 * edge ** 1.6) * rnd.uniform(0.6, 1.25) / b) * b
            for y in range(H - h, H + b, b):
                k = rnd.uniform(0.86, 1.12) * (1.18 if y == H - h else 1)
                d.rectangle((x, y, x + b, y + b), fill=tuple(min(255, int(v * k)) for v in c))
            x += b
    return img


def place(img, name, size, at, angle=0, flip=False, glow=None, line=9, ink=(16, 14, 40), blur=0, dim=None, shadow=True):
    """a cut-out with a dark outline and a coloured glow behind it; at = its middle, size = its height"""
    a = Image.open(os.path.join(HERE, "actors", name + ".png")).convert("RGBA")
    a = a.crop(a.getbbox())
    if flip:
        a = a.transpose(Image.FLIP_LEFT_RIGHT)
    a = a.resize((round(a.width * size / a.height), round(size)), Image.LANCZOS)
    if angle:
        a = a.rotate(angle, Image.BICUBIC, expand=True)
    rgb = ImageEnhance.Contrast(ImageEnhance.Color(a.convert("RGB")).enhance(1.28)).enhance(1.1)
    if dim:
        rgb = Image.blend(rgb, Image.new("RGB", rgb.size, dim[0]), dim[1])
    pad = 90
    big = Image.new("RGBA", (a.width + pad * 2, a.height + pad * 2))
    big.paste(rgb, (pad, pad), a.getchannel("A"))
    al = big.getchannel("A")
    x, y = round(at[0] - big.width / 2), round(at[1] - big.height / 2)
    if glow:
        g = Image.new("L", (W, H), 0)
        g.paste(al, (x, y))
        soft = ImageChops.lighter(g.filter(ImageFilter.GaussianBlur(55)), g.filter(ImageFilter.GaussianBlur(22)).point(lambda v: v * 0.8))
        img = add(img, Image.composite(Image.new("RGB", (W, H), glow), Image.new("RGB", (W, H)), soft))
    if line:
        o = al.point(lambda v: 255 if v > 100 else 0).filter(ImageFilter.GaussianBlur(line * 0.75)).point(lambda v: min(255, max(0, (v - 14) * 9)))
        img.paste(Image.new("RGB", big.size, ink), (x, y), o)
    if blur:
        big = big.filter(ImageFilter.GaussianBlur(blur))
        al = big.getchannel("A")
    img.paste(big.convert("RGB"), (x, y), al)
    return img


def bubbles(img, n, seed, big=26):
    rnd = random.Random(seed)
    lay = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(lay)
    for _ in range(n):
        r = rnd.uniform(4, big) * rnd.uniform(0.3, 1)
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(190, 240, 255, 50), outline=(235, 252, 255, 210), width=max(2, int(r / 6)))
        d.ellipse((x - r * 0.55, y - r * 0.6, x - r * 0.1, y - r * 0.15), fill=(255, 255, 255, 230))
    img.paste(lay.convert("RGB"), (0, 0), lay.getchannel("A"))
    return img


def bits(img, cx, cy, n, colours, seed, near=200, far=900):
    """pixel sparks flying out from a point"""
    rnd = random.Random(seed)
    d = ImageDraw.Draw(img)
    for _ in range(n):
        a, r = rnd.uniform(0, math.tau), rnd.uniform(near, far)
        s = rnd.uniform(7, 24)
        x, y, t = cx + math.cos(a) * r, cy + math.sin(a) * r * 0.75, rnd.uniform(0, 1.5)
        q = [(x + math.cos(t + k * math.pi / 2) * s, y + math.sin(t + k * math.pi / 2) * s) for k in range(4)]
        d.polygon([(px + 3, py + 4) for px, py in q], fill=(20, 14, 40))
        d.polygon(q, fill=rnd.choice(colours))
    return img


def words(text, size, top, bottom, ink=(26, 14, 52), stroke=None, angle=0):
    f = ImageFont.truetype(FONT, size)
    s = stroke or max(8, size // 9)
    b = f.getbbox(text, stroke_width=s)
    w, h = b[2] - b[0] + s * 4, b[3] - b[1] + s * 5
    ox, oy = s * 2 - b[0], s * 2 - b[1]
    lay = Image.new("RGBA", (w, h))

    def m(dx, dy, sw):
        i = Image.new("L", (w, h), 0)
        ImageDraw.Draw(i).text((ox + dx, oy + dy), text, font=f, fill=255, stroke_width=sw, stroke_fill=255)
        return i
    for k in range(int(s * 1.1), -1, -1):  # solid depth under the letters
        lay.paste((*ink, 255), (0, 0), m(0, k, s))
    lay.paste((255, 255, 255, 255), (0, 0), m(0, 0, max(2, s // 3)))
    fill = m(0, 0, 0)
    bb = fill.getbbox()
    k = np.clip((np.arange(h) - bb[1]) / (bb[3] - bb[1]), 0, 1)[:, None]
    g = (np.array(top) * (1 - k) + np.array(bottom) * k)
    g[:int(bb[1] + (bb[3] - bb[1]) * 0.45)] = np.minimum(255, g[:int(bb[1] + (bb[3] - bb[1]) * 0.45)] + 26)
    lay.paste(Image.fromarray(np.repeat(g[:, None, :], w, 1).astype(np.uint8)), (0, 0), fill)
    return lay.rotate(angle, Image.BICUBIC, expand=True) if angle else lay


def put(img, lay, at):
    x, y = round(at[0] - lay.width / 2), round(at[1] - lay.height / 2)
    sh = Image.new("L", (W, H), 0)
    sh.paste(lay.getchannel("A"), (x, y + 12))
    img = Image.composite(Image.new("RGB", (W, H), (8, 8, 30)), img, sh.filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * 0.6)))
    img.paste(lay.convert("RGB"), (x, y), lay.getchannel("A"))
    return img


def title(img, at, k=1.0, angle=3):
    gold = ((255, 240, 90), (255, 140, 20))
    img = put(img, words("STEAL A", int(118 * k), (255, 255, 255), (150, 225, 255), angle=angle), (at[0] - 8 * k, at[1] - 92 * k))
    return put(img, words("FISH", int(225 * k), *gold, angle=angle), (at[0] + 6 * k, at[1] + 58 * k))


def finish(img, name):
    y, x = np.mgrid[0:H, 0:W]
    v = np.clip(1.12 - 0.42 * (np.hypot((x - W / 2) / W, (y - H / 2) / H) * 1.7) ** 2.4, 0.45, 1)
    img = Image.fromarray((np.asarray(img) * v[..., None]).clip(0, 255).astype(np.uint8))
    img = ImageEnhance.Color(img).enhance(1.08).filter(ImageFilter.UnsharpMask(2, 60, 2))
    img.save(os.path.join(HERE, name))
    print(name, os.path.getsize(os.path.join(HERE, name)) // 1024, "KB")


def megalodon():
    im = gradient([(0, (70, 225, 250)), (0.45, (10, 130, 215)), (1, (6, 34, 110))])
    im = add(im, radial(520, 380, 1000, (120, 170, 120)))
    im = add(im, shafts((200, 250, 255), 4))
    im = add(im, burst(1130, 560, 34, (90, 190, 240), 260, 3, 0.4))
    reef(im, [((22, 70, 150), 1.7, 30), ((150, 40, 130), 1.0, 24), ((255, 120, 90), 0.5, 20)], 5)
    im = place(im, "tang", 150, (170, 640), 8, glow=(20, 70, 120), dim=((10, 90, 190), 0.25), line=6)
    im = place(im, "megalodon", 1000, (1330, 590), -4, flip=True, glow=(20, 80, 160), line=12)
    im = place(im, "player", 690, (500, 745), 14, glow=(255, 170, 40), line=10)
    im = bubbles(im, 46, 8)
    im = title(im, (370, 190), 1.08)
    finish(im, "Thumbnail_6_Megalodon.png")


def hatch():
    im = gradient([(0, (110, 40, 220)), (0.5, (30, 110, 240)), (1, (10, 200, 220))])
    im = add(im, radial(960, 740, 800, (255, 190, 60), 1.5))
    im = add(im, burst(960, 720, 30, (235, 150, 60), 60, 9, 0.5))
    reef(im, [((40, 50, 170), 1.2, 30), ((210, 50, 150), 0.7, 24), ((255, 170, 60), 0.35, 20)], 7)
    im = place(im, "whale", 520, (1480, 360), -6, flip=True, glow=(120, 190, 255), line=9)
    im = place(im, "koi", 480, (420, 400), 10, flip=True, glow=(255, 130, 50), line=9)
    im = place(im, "rainbow", 640, (1420, 800), 0, glow=(255, 120, 220), line=10)
    im = place(im, "clown", 330, (420, 860), -6, flip=True, glow=(255, 150, 50), line=8)
    im = place(im, "puffer", 250, (170, 660), 6, glow=(255, 220, 80), line=8)
    im = place(im, "egg", 620, (930, 770), 0, glow=(255, 220, 90), line=12)
    im = bits(im, 950, 720, 60, [(255, 235, 90), (255, 130, 60), (110, 240, 255), (255, 110, 210)], 6, 330, 1100)
    im = title(im, (960, 185), 1.08)
    finish(im, "Thumbnail_7_Hatch.png")


def kraken():
    im = gradient([(0, (120, 50, 210)), (0.5, (50, 20, 130)), (1, (10, 6, 50))])
    im = add(im, radial(1000, 560, 1100, (190, 50, 200), 1.4))
    im = add(im, burst(1050, 560, 36, (170, 90, 255), 300, 5, 0.45))
    reef(im, [((40, 20, 100), 1.8, 30), ((20, 130, 140), 0.9, 24), ((60, 235, 190), 0.4, 20)], 3)
    im = place(im, "kraken", 980, (1330, 590), 0, glow=(200, 60, 255), line=12)
    im = place(im, "player2", 660, (400, 745), 12, flip=True, glow=(255, 180, 60), line=10)
    im = bubbles(im, 40, 12)
    im = title(im, (370, 190), 1.08)
    finish(im, "Thumbnail_8_Kraken.png")


if __name__ == "__main__":
    megalodon(), hatch(), kraken()
