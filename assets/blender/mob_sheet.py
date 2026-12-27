# Puts boxlib's preview tiles together (plain python + Pillow):  python mob_sheet.py <Family>
#   assets/previews/mobs/<Family>_lineup.png and <Family>_<ClipSet>_poses.png
import json, math, os, sys
from PIL import Image, ImageDraw, ImageFont

PREV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "previews", "mobs")
fam = sys.argv[1]
jobs = json.load(open(os.path.join(PREV, "_tiles", fam + ".json")))


def sheet(items, cols, w, h, out):
    font = ImageFont.truetype("arialbd.ttf", max(16, h // 16))
    rows = math.ceil(len(items) / cols)
    im = Image.new("RGB", (cols * w, rows * h), (20, 60, 90))
    d = ImageDraw.Draw(im)
    for k, (name, f) in enumerate(items):
        x, y = k % cols * w, k // cols * h
        im.paste(Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
        d.text((x + w / 2, y + h - 8), name, font=font, fill="white", anchor="ms", stroke_width=3, stroke_fill=(15, 40, 60))
    im.save(out)
    print(out, im.size)


n = len(jobs["lineup"])
if n:
    sheet(jobs["lineup"], min(4, n), 480, 360, os.path.join(PREV, fam + "_lineup.png"))
for cs, (species, row) in jobs["poses"].items():
    sheet(row, 7, 300, 225, os.path.join(PREV, f"{fam}_{cs}_poses.png"))
