# Store chat: game pass and developer product icons, 512x512, in the Sunset Lagoon sea-glass style.
# Roblox shows pass icons in a circle, so the symbol and label stay inside the middle 80%.
#   python make_icons.py   -> assets/store/icons/<Key>.png  (+ icons/_sheet.png to look at them all)
import math, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "icons")
FONT = "C:/Windows/Fonts/seguibl.ttf"
SS = 4  # supersampling
N = 512 * SS
INK = (72, 32, 58)
CREAM = (255, 242, 220)
GOLD = (255, 205, 95)
CORAL = (255, 132, 112)
TEAL = (34, 150, 160)


def s(v):
    return int(v * SS)


def bg(top, bottom):
    img = Image.new("RGB", (N, N))
    d = ImageDraw.Draw(img)
    for y in range(N):
        t = y / N
        d.line([(0, y), (N, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    # sea-glass glow behind the symbol
    glow = Image.new("L", (N, N), 0)
    ImageDraw.Draw(glow).ellipse((s(96), s(70), s(416), s(390)), fill=120)
    glow = glow.filter(ImageFilter.GaussianBlur(s(40)))
    img.paste(Image.new("RGB", (N, N), (255, 240, 210)), (0, 0), glow)
    # coral ring inside the circle crop + a thin cream ring
    d = ImageDraw.Draw(img)
    d.ellipse((s(18), s(18), s(494), s(494)), outline=CORAL, width=s(16))
    d.ellipse((s(34), s(34), s(478), s(478)), outline=CREAM, width=s(4))
    return img


def outlined(d, xy, shape, fill, width=10, **kw):
    getattr(d, shape)(xy, fill=fill, outline=INK, width=s(width), **kw)


def label(img, text, y=372, size=78):
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, s(size))
    bb = d.textbbox((0, 0), text, font=f, stroke_width=s(10))
    w = bb[2] - bb[0]
    while w > s(400):
        size -= 4
        f = ImageFont.truetype(FONT, s(size))
        bb = d.textbbox((0, 0), text, font=f, stroke_width=s(10))
        w = bb[2] - bb[0]
    d.text(((N - w) // 2 - bb[0], s(y) - bb[1]), text, font=f, fill=CREAM, stroke_width=s(10), stroke_fill=INK)


def star(d, cx, cy, r, color, points=4):
    pts = []
    for i in range(points * 2):
        a = math.pi * i / points - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.38
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.polygon(pts, fill=color)


def egg(d, cx, cy, rx, ry, color=GOLD, spots=True):
    outlined(d, (cx - rx, cy - ry, cx + rx, cy + ry), "ellipse", color, 12)
    if spots:
        for (ox, oy, r) in ((-0.35, -0.3, 0.16), (0.3, 0.05, 0.2), (-0.15, 0.4, 0.13)):
            d.ellipse((cx + ox * rx - r * rx, cy + oy * ry - r * rx, cx + ox * rx + r * rx, cy + oy * ry + r * rx), fill=CORAL)
    d.ellipse((cx - rx * 0.55, cy - ry * 0.75, cx - rx * 0.15, cy - ry * 0.35), fill=(255, 250, 230))


def coin(d, cx, cy, r):
    outlined(d, (cx - r, cy - r * 0.5, cx + r, cy + r * 0.5), "ellipse", GOLD, 9)
    d.ellipse((cx - r * 0.6, cy - r * 0.28, cx + r * 0.6, cy + r * 0.28), outline=(220, 150, 40), width=s(5))


def gem(d, cx, cy, r, color=(170, 130, 255)):
    pts = [(cx - r, cy - r * 0.35), (cx - r * 0.5, cy - r * 0.85), (cx + r * 0.5, cy - r * 0.85), (cx + r, cy - r * 0.35), (cx, cy + r)]
    outlined(d, pts, "polygon", color, 10)
    light = tuple(min(255, c + 70) for c in color)
    d.polygon([(cx - r * 0.5, cy - r * 0.85), (cx + r * 0.5, cy - r * 0.85), (cx + r * 0.25, cy - r * 0.35), (cx - r * 0.25, cy - r * 0.35)], fill=light)
    d.line([(cx - r, cy - r * 0.35), (cx + r, cy - r * 0.35)], fill=INK, width=s(6))


def tank(d, x0, y0, x1, y1, water=(90, 200, 230)):
    outlined(d, (x0, y1 - s(26), x1, y1), "rounded_rectangle", (176, 122, 78), 9, radius=s(8))
    outlined(d, (x0 + s(8), y0, x1 - s(8), y1 - s(26)), "rounded_rectangle", water, 9, radius=s(14))
    d.rectangle((x0 + s(20), y0 + s(14), x0 + s(34), y1 - s(46)), fill=(220, 250, 255))


def icon(key, top, bottom, draw, text):
    img = bg(top, bottom)
    d = ImageDraw.Draw(img)
    draw(d)
    if text:
        label(img, text)
    img = img.resize((512, 512), Image.LANCZOS)
    img.save(os.path.join(OUT, key + ".png"))
    return img


def vip(d):
    c = s(256)
    pts = [(s(120), s(300)), (s(130), s(150)), (s(190), s(220)), (c, s(110)), (s(322), s(220)), (s(382), s(150)), (s(392), s(300))]
    outlined(d, pts, "polygon", GOLD, 12)
    outlined(d, (s(118), s(292), s(394), s(336)), "rounded_rectangle", (255, 180, 60), 12, radius=s(10))
    for x in (s(190), c, s(322)):
        outlined(d, (x - s(18), s(296), x + s(18), s(332)), "ellipse", CORAL, 6)
    for (x, y) in ((s(130), s(150)), (c, s(110)), (s(382), s(150))):
        outlined(d, (x - s(16), y - s(16), x + s(16), y + s(16)), "ellipse", CREAM, 6)


def fast_hatch(d):
    egg(d, s(220), s(220), s(92), s(122))
    d.line([(s(140), s(215)), (s(175), s(195)), (s(200), s(230)), (s(232), s(200)), (s(262), s(228)), (s(300), s(205))], fill=INK, width=s(9))
    bolt = [(s(340), s(110)), (s(290), s(215)), (s(330), s(215)), (s(300), s(320)), (s(395), s(185)), (s(352), s(185)), (s(388), s(110))]
    outlined(d, bolt, "polygon", (255, 220, 80), 10)


def auto_collect(d):
    for i, (x, y) in enumerate(((s(200), s(300)), (s(200), s(268)), (s(200), s(236)), (s(310), s(300)), (s(310), s(268)))):
        coin(d, x, y, s(62))
    d.arc((s(130), s(80), s(380), s(290)), start=200, end=340, fill=CREAM, width=s(22))
    d.polygon([(s(372), s(150)), (s(400), s(205)), (s(340), s(195))], fill=CREAM)


def extra_hatch(d):
    tank(d, s(110), s(150), s(240), s(330), (120, 210, 240))
    tank(d, s(272), s(150), s(402), s(330), (120, 210, 240))
    egg(d, s(175), s(235), s(34), s(44), spots=False)
    egg(d, s(337), s(235), s(34), s(44), spots=False)


def backpack(d):
    outlined(d, (s(150), s(120), s(362), s(340)), "rounded_rectangle", (200, 150, 100), 12, radius=s(50))
    outlined(d, (s(170), s(110), s(342), s(210)), "rounded_rectangle", (176, 122, 78), 12, radius=s(40))
    outlined(d, (s(190), s(240), s(322), s(320)), "rounded_rectangle", (220, 175, 120), 10, radius=s(20))
    d.arc((s(210), s(70), s(302), s(150)), start=180, end=360, fill=INK, width=s(14))
    # a fish poking out
    outlined(d, (s(300), s(80), s(400), s(140)), "ellipse", (255, 150, 90), 9)
    d.polygon([(s(300), s(110)), (s(270), s(84)), (s(270), s(136))], fill=(255, 150, 90), outline=INK)
    d.ellipse((s(368), s(100), s(382), s(114)), fill=INK)


def radio(d):
    # a scallop shell radio with music notes
    cx, cy = s(220), s(290)
    pts = [(cx, cy)]
    for i in range(0, 181, 10):
        a = math.radians(180 + i)
        pts.append((cx + math.cos(a) * s(130), cy + math.sin(a) * s(150)))
    outlined(d, pts, "polygon", (255, 170, 150), 12)
    for i in range(1, 6):
        a = math.radians(180 + i * 30)
        d.line([(cx, cy), (cx + math.cos(a) * s(125), cy + math.sin(a) * s(145))], fill=(220, 110, 100), width=s(8))
    outlined(d, (cx - s(40), cy - s(10), cx + s(40), cy + s(30)), "rounded_rectangle", (176, 122, 78), 9, radius=s(8))
    for (x, y) in ((s(340), s(170)), (s(400), s(130))):
        outlined(d, (x - s(26), y - s(18), x + s(18), y + s(18)), "ellipse", CREAM, 8)
        d.line([(x + s(14), y), (x + s(14), y - s(90))], fill=INK, width=s(10))
    d.line([(s(354), s(80)), (s(414), s(40))], fill=INK, width=s(16))


def emotes(d):
    skin, shirt, legs = (232, 178, 130), TEAL, CORAL
    outlined(d, (s(206), s(90), s(306), s(190)), "rectangle", skin, 10)
    d.rectangle((s(228), s(130), s(244), s(150)), fill=INK)
    d.rectangle((s(268), s(130), s(284), s(150)), fill=INK)
    d.arc((s(232), s(140), s(280), s(176)), start=10, end=170, fill=INK, width=s(7))
    outlined(d, (s(196), s(196), s(316), s(296)), "rectangle", shirt, 10)
    outlined(d, [(s(196), s(206)), (s(140), s(110)), (s(108), s(128)), (s(170), s(236))], "polygon", shirt, 10)
    outlined(d, [(s(316), s(206)), (s(372), s(110)), (s(404), s(128)), (s(342), s(236))], "polygon", shirt, 10)
    outlined(d, (s(200), s(296), s(252), s(350)), "rectangle", legs, 10)
    outlined(d, (s(260), s(296), s(312), s(350)), "rectangle", legs, 10)
    star(d, s(110), s(220), s(30), CREAM)
    star(d, s(405), s(225), s(26), CREAM)


def tide_skins(d):
    outlined(d, (s(100), s(110), s(412), s(330)), "rounded_rectangle", (120, 230, 230), 12, radius=s(28))
    d.polygon([(s(112), s(240)), (s(170), s(220)), (s(230), s(245)), (s(290), s(220)), (s(350), s(245)), (s(400), s(225)), (s(400), s(318)), (s(112), s(318))], fill=(60, 170, 200))
    outlined(d, (s(90), s(316), s(422), s(346)), "rounded_rectangle", (240, 220, 255), 10, radius=s(8))
    outlined(d, (s(210), s(150), s(300), s(200)), "ellipse", (255, 150, 90), 8)
    d.polygon([(s(210), s(175)), (s(178), s(150)), (s(178), s(200))], fill=(255, 150, 90))
    for (x, y, r) in ((s(140), s(140), 26), (s(380), s(150), 34), (s(350), s(280), 22)):
        star(d, x, y, s(r), (255, 255, 255))


def sunset_decor(d):
    # a glowing lantern on a post with a palm leaf
    d.line([(s(256), s(70)), (s(256), s(110))], fill=INK, width=s(10))
    outlined(d, (s(196), s(105), s(316), s(130)), "rounded_rectangle", (176, 122, 78), 9, radius=s(8))
    outlined(d, (s(186), s(126), s(326), s(300)), "rounded_rectangle", (255, 190, 90), 12, radius=s(40))
    d.ellipse((s(220), s(160), s(292), s(260)), fill=(255, 240, 190))
    for x in (s(226), s(286)):
        d.line([(x, s(132)), (x, s(294))], fill=(220, 130, 60), width=s(7))
    outlined(d, (s(196), s(296), s(316), s(322)), "rounded_rectangle", (176, 122, 78), 9, radius=s(8))
    star(d, s(132), s(170), s(30), CREAM)
    star(d, s(385), s(230), s(26), CREAM)


def gems(n):
    def draw(d):
        spots = [(s(256), s(220), 110)] if n == 1 else [(s(200), s(240), 80), (s(310), s(240), 80), (s(256), s(170), 90)]
        if n >= 3:
            spots = [(s(160), s(260), 62), (s(352), s(260), 62), (s(206), s(186), 76), (s(306), s(186), 76), (s(256), s(250), 90)]
        if n >= 4:
            spots += [(s(256), s(120), 70)]
        for (x, y, r) in spots:
            gem(d, x, y, s(r))
    return draw


def fireworks(d):
    for (cx, cy, r, col) in ((s(200), s(180), 120, (255, 150, 110)), (s(330), s(240), 90, GOLD), (s(330), s(130), 60, (150, 230, 230))):
        for i in range(12):
            a = math.pi * 2 * i / 12
            d.line([(cx + math.cos(a) * s(r) * 0.25, cy + math.sin(a) * s(r) * 0.25), (cx + math.cos(a) * s(r), cy + math.sin(a) * s(r))], fill=col, width=s(12))
            d.ellipse((cx + math.cos(a) * s(r) - s(9), cy + math.sin(a) * s(r) - s(9), cx + math.cos(a) * s(r) + s(9), cy + math.sin(a) * s(r) + s(9)), fill=CREAM)


def fish(d, cx, cy, l, col, belly=CREAM, left=False):
    k = -1 if left else 1
    d.polygon([(cx - k * l * 0.42, cy), (cx - k * l * 0.78, cy - l * 0.3), (cx - k * l * 0.66, cy), (cx - k * l * 0.78, cy + l * 0.3)], fill=col, outline=INK, width=s(9))
    d.polygon([(cx - l * 0.12, cy - l * 0.24), (cx - k * l * 0.16, cy - l * 0.5), (cx + k * l * 0.16, cy - l * 0.24)], fill=col, outline=INK, width=s(9))
    outlined(d, (cx - l * 0.52, cy - l * 0.28, cx + l * 0.52, cy + l * 0.28), "ellipse", col, 10)
    d.chord((cx - l * 0.46, cy - l * 0.22, cx + l * 0.46, cy + l * 0.24), 20, 160, fill=belly)
    ex = cx + k * l * 0.3
    d.ellipse((ex - l * 0.06, cy - l * 0.12, ex + l * 0.06, cy), fill=INK)
    d.ellipse((ex - l * 0.02, cy - l * 0.1, ex + l * 0.03, cy - l * 0.05), fill=(255, 255, 255))


def shell(d, cx, cy, r, col=(255, 170, 190)):
    pts = [(cx, cy + r * 0.8)]
    for i in range(13):
        a = math.pi + math.pi * i / 12
        rr = r * (1.0 if i % 2 == 0 else 0.9)
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.polygon(pts, fill=col, outline=INK, width=s(9))
    for i in range(1, 6):
        a = math.pi + math.pi * i / 6
        d.line([(cx, cy + r * 0.7), (cx + math.cos(a) * r * 0.82, cy + math.sin(a) * r * 0.82)], fill=CREAM, width=s(7))


def starter_pack(d):
    outlined(d, (s(150), s(200), s(362), s(350)), "rectangle", (255, 120, 90), 12)
    outlined(d, (s(134), s(160), s(378), s(214)), "rectangle", (255, 150, 110), 12)
    d.rectangle((s(238), s(166), s(274), s(344)), fill=GOLD)
    d.ellipse((s(176), s(96), s(256), s(162)), outline=GOLD, width=s(20))
    d.ellipse((s(256), s(96), s(336), s(162)), outline=GOLD, width=s(20))
    shell(d, s(140), s(320), s(48))
    shell(d, s(372), s(320), s(48))


def boat_skins(d):
    for (oy, hull, trim, sail) in ((0, (30, 28, 60), (90, 255, 220), (255, 90, 200)),):
        d.polygon([(s(110), s(262)), (s(402), s(262)), (s(346), s(350)), (s(166), s(350))], fill=hull, outline=INK, width=s(12))
        d.rectangle((s(122), s(262), s(390), s(282)), fill=trim)
        d.rectangle((s(246), s(96), s(262), s(262)), fill=INK)
        d.polygon([(s(270), s(104)), (s(270), s(246)), (s(378), s(246))], fill=GOLD, outline=INK, width=s(9))
        d.polygon([(s(238), s(124)), (s(238), s(246)), (s(146), s(246))], fill=sail, outline=INK, width=s(9))
    star(d, s(388), s(140), s(38), CREAM)
    star(d, s(122), s(160), s(28), CREAM)


def hatch_all(d):
    for (x, y) in ((170, 270), (342, 270), (256, 220)):
        egg(d, s(x), s(y), s(62), s(82))
        z = [(x - 58, y), (x - 34, y - 20), (x - 12, y + 10), (x + 12, y - 16), (x + 36, y + 12), (x + 58, y - 6)]
        d.line([(s(a), s(b)) for a, b in z], fill=INK, width=s(9))
    star(d, s(256), s(96), s(46), GOLD)
    star(d, s(150), s(150), s(30), CREAM)
    star(d, s(364), s(150), s(30), CREAM)


def shell_shower(d):
    for (x, y, r, c) in ((256, 230, 92, (255, 150, 190)), (140, 170, 48, GOLD), (372, 170, 48, (150, 230, 230)), (150, 316, 44, (190, 150, 255)), (364, 316, 44, CORAL)):
        shell(d, s(x), s(y), s(r), c)


def giant_parade(d):
    fish(d, s(270), s(180), s(220), (70, 120, 200))
    fish(d, s(200), s(300), s(130), CORAL)
    fish(d, s(350), s(306), s(110), GOLD)


SET = [
    ("VIP", (255, 170, 90), (150, 60, 110), vip, "VIP"),
    ("FastHatch", (255, 160, 110), (170, 70, 110), fast_hatch, "2X HATCH"),
    ("AutoCollect", (120, 210, 150), (30, 100, 110), auto_collect, "AUTO"),
    ("ExtraHatcheries", (110, 200, 230), (40, 80, 140), extra_hatch, "+2"),
    ("BigBackpack", (240, 190, 130), (140, 80, 80), backpack, "+30"),
    ("Radio", (255, 150, 180), (120, 50, 120), radio, "RADIO"),
    ("Emotes", (255, 200, 120), (180, 80, 90), emotes, "EMOTES"),
    ("TideSkins", (130, 220, 230), (60, 70, 150), tide_skins, "SKINS"),
    ("SunsetDecor", (255, 160, 100), (130, 50, 90), sunset_decor, "DECOR"),
    ("Gems150", (180, 150, 255), (70, 50, 140), gems(1), "150"),
    ("Gems650", (180, 150, 255), (70, 50, 140), gems(2), "650"),
    ("Gems1400", (180, 150, 255), (70, 50, 140), gems(3), "1,400"),
    ("Gems3600", (180, 150, 255), (70, 50, 140), gems(4), "3,600"),
    ("Fireworks", (110, 70, 150), (40, 30, 90), fireworks, "SHOW"),
    ("StarterPack", (255, 200, 130), (200, 80, 100), starter_pack, "STARTER"),
    ("BoatSkins", (110, 190, 240), (50, 50, 130), boat_skins, "BOATS"),
    ("HatchAll", (255, 190, 120), (170, 80, 110), hatch_all, "HATCH ALL"),
    ("ShellShower", (200, 160, 255), (90, 60, 160), shell_shower, "FOR ALL"),
    ("GiantParade", (150, 220, 255), (40, 90, 170), giant_parade, "PARADE"),
]

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    imgs = [icon(*row) for row in SET]
    cols = 5
    sheet = Image.new("RGB", (cols * 270, math.ceil(len(imgs) / cols) * 270), (40, 30, 50))
    for i, im in enumerate(imgs):
        # preview as Roblox shows them: circle-cropped, at 256 px
        small = im.resize((256, 256), Image.LANCZOS)
        mask = Image.new("L", (256, 256), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 255, 255), fill=255)
        sheet.paste(small, ((i % cols) * 270 + 7, (i // cols) * 270 + 7), mask)
    sheet.save(os.path.join(OUT, "_sheet.png"))
    print("wrote", len(imgs), "icons")
