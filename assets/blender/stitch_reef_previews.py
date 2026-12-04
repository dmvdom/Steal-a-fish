# Stitches the zone rows rendered by make_reefs.py into assets/previews/ReefKit_Zones.png (run with normal Python + Pillow).
import os
from PIL import Image
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "previews")
ims = [Image.open(os.path.join(P, f"_zone_row{r}.png")).convert("RGB") for r in range(8)]
sheet = Image.new("RGB", (2000, 520 * 4), (20, 24, 34))
for k, im in enumerate(ims):
    sheet.paste(im, ((k % 2) * 1000, (k // 2) * 520))
sheet.save(os.path.join(P, "ReefKit_Zones.png"))
for r in range(8):
    os.remove(os.path.join(P, f"_zone_row{r}.png"))
print("ReefKit_Zones.png")
