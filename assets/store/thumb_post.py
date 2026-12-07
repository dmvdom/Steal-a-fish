# Store chat: finishes the Blender thumbnail renders (assets/store/raw/thumb_<opt>_raw.png):
# soft bloom on the glowing egg and lanterns, a warm vignette, and the STEAL A FISH title.
#   python thumb_post.py            -> assets/store/Thumbnail_1_Shore.png, _2_ShellSquare.png, _3_LochNess.png
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops, ImageEnhance

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "C:/Windows/Fonts/seguibl.ttf"  # Segoe UI Black, ships with Windows
INK = (72, 32, 58)  # plum outline (the UI's INK)
TOP, BOTTOM = (255, 236, 150), (255, 132, 96)  # gold -> coral fill

SHOTS = [
    ("shore", "Thumbnail_1_Shore.png", "top"),
    ("square", "Thumbnail_2_ShellSquare.png", "top"),
    ("nessie", "Thumbnail_3_LochNess.png", "topright"),
    ("shoreblue", "Thumbnail_1_Shore_BlueLegs.png", "top"),  # classic avatar with blue legs
    ("shark", "Thumbnail_4_SharkChase.png", "top"),  # underwater chase (make_thumbnail_shark.py)
    ("greatwhite", "Thumbnail_5_GreatWhite.png", "top"),  # THUMB_SHOT=greatwhite make_thumbnail_shark.py
]


def bloom(img: Image.Image) -> Image.Image:
    lum = img.convert("L").point(lambda v: 255 if v > 215 else int(max(0, v - 170) * 3))
    glow_src = ImageChops.multiply(img, Image.merge("RGB", [lum] * 3))
    glow = glow_src.filter(ImageFilter.GaussianBlur(28))
    glow2 = glow_src.filter(ImageFilter.GaussianBlur(8))
    return ImageChops.screen(ImageChops.screen(img, glow), glow2)


def vignette(img: Image.Image, tone=(60, 25, 55)) -> Image.Image:
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse((-w * 0.25, -h * 0.35, w * 1.25, h * 1.35), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(160))
    dark = Image.new("RGB", (w, h), tone)
    return Image.composite(img, Image.blend(img, dark, 0.45), mask)


def gradient_text(size, text, font, stroke):
    """RGBA image of the title: gradient fill, thick plum outline, a deeper drop shadow."""
    pad = stroke * 3
    bbox = font.getbbox(text, stroke_width=stroke)
    tw, th = bbox[2] - bbox[0] + pad * 2, bbox[3] - bbox[1] + pad * 2
    ox, oy = pad - bbox[0], pad - bbox[1]
    layer = Image.new("RGBA", (tw, th + stroke * 2), (0, 0, 0, 0))
    # shadow
    sh = Image.new("L", layer.size, 0)
    ImageDraw.Draw(sh).text((ox, oy + stroke * 1.4), text, font=font, fill=255, stroke_width=stroke, stroke_fill=255)
    layer.paste(Image.new("RGBA", layer.size, (40, 14, 40, 200)), (0, 0), sh.filter(ImageFilter.GaussianBlur(4)))
    # outline
    ol = Image.new("L", layer.size, 0)
    ImageDraw.Draw(ol).text((ox, oy), text, font=font, fill=255, stroke_width=stroke, stroke_fill=255)
    layer.paste(Image.new("RGBA", layer.size, INK + (255,)), (0, 0), ol)
    # fill with a vertical gradient + a glossy top band
    fill_mask = Image.new("L", layer.size, 0)
    ImageDraw.Draw(fill_mask).text((ox, oy), text, font=font, fill=255)
    grad = Image.new("RGBA", layer.size)
    gd = ImageDraw.Draw(grad)
    y0, y1 = oy + bbox[1], oy + bbox[3]
    for y in range(layer.size[1]):
        t = min(1, max(0, (y - y0) / max(1, y1 - y0)))
        c = tuple(int(TOP[i] + (BOTTOM[i] - TOP[i]) * t) for i in range(3))
        gd.line([(0, y), (layer.size[0], y)], fill=c + (255,))
    layer.paste(grad, (0, 0), fill_mask)
    gloss = Image.new("L", layer.size, 0)
    ImageDraw.Draw(gloss).rectangle((0, y0, layer.size[0], y0 + (y1 - y0) * 0.38), fill=70)
    layer.paste(Image.new("RGBA", layer.size, (255, 255, 255, 255)), (0, 0), ImageChops.multiply(gloss, fill_mask))
    return layer


def title_block(width):
    big = ImageFont.truetype(FONT, int(width * 0.105))
    small = ImageFont.truetype(FONT, int(width * 0.135))
    line1 = gradient_text(None, "STEAL A", big, max(6, int(width * 0.0075)))
    line2 = gradient_text(None, "FISH", small, max(7, int(width * 0.009)))
    w = max(line1.width, line2.width)
    h = line1.height + line2.height - int(width * 0.03)
    block = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    block.alpha_composite(line1, ((w - line1.width) // 2, 0))
    block.alpha_composite(line2, ((w - line2.width) // 2, line1.height - int(width * 0.03)))
    return block.rotate(4, resample=Image.BICUBIC, expand=True)


def finish(opt, out_name, where):
    raw = os.path.join(HERE, "raw", "thumb_%s_raw.png" % opt)
    img = Image.open(raw).convert("RGB")
    if opt in ("shark", "greatwhite"):  # underwater: more punch through the haze, deep-sea vignette
        img = ImageEnhance.Contrast(img).enhance(1.22)
        img = ImageEnhance.Color(img).enhance(1.3)
        img = vignette(bloom(img), (6, 28, 60))
    else:
        img = vignette(bloom(img))
    w, h = img.size
    block = title_block(w)
    scale = (h * 0.42) / block.height
    block = block.resize((int(block.width * scale), int(block.height * scale)), Image.LANCZOS)
    if where == "topright":
        pos = (w - block.width - int(w * 0.03), int(h * 0.03))
    else:
        pos = ((w - block.width) // 2, int(h * 0.015))
    out = img.convert("RGBA")
    out.alpha_composite(block, pos)
    out.convert("RGB").save(os.path.join(HERE, out_name))
    print("wrote", out_name)


if __name__ == "__main__":
    for opt, name, where in SHOTS:
        if os.path.exists(os.path.join(HERE, "raw", "thumb_%s_raw.png" % opt)):
            finish(opt, name, where)
