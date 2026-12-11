"""Montage the fish_batch3 previews of one chunk into a labelled sheet: python sheet3.py <chunk>"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
c = sys.argv[1]
tmp = os.path.join(os.environ["TEMP"], "fb3prev")
items = json.load(open(os.path.join(tmp, f"{c}.json")))
cols, cell = 7, 220
rows = (len(items) + cols - 1) // cols
img = Image.new("RGB", (cols * cell, rows * (cell + 26)), (20, 40, 60))
d = ImageDraw.Draw(img)
try:
    font = ImageFont.truetype("arialbd.ttf", 17)
except OSError:
    font = ImageFont.load_default()
for i, (name, p) in enumerate(items):
    x, y = (i % cols) * cell, (i // cols) * (cell + 26)
    img.paste(Image.open(p).convert("RGB").resize((cell, cell)), (x, y))
    w = d.textlength(name, font=font)
    d.text((x + (cell - w) / 2, y + cell + 3), name, fill=(255, 255, 255), font=font)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "previews", f"FishBatch3_{c}_sheet.png")
img.save(out)
print(out)
