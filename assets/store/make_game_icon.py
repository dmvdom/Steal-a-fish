# Store chat: the experience icon (512x512) from the Great White thumbnail scene.
# Source: raw/icon_greatwhite_raw.png, a 2048x2048 render of
#   THUMB_SHOT=greatwhite blender -b -P ../blender/make_thumbnail_shark.py -- raw/icon_greatwhite_raw.png 2048 2048
# Crops in close on the avatar, egg and open jaws, adds the same bloom, vignette and title as the
# thumbnails (thumb_post.py), and keeps the title clear of the rounded corners Roblox puts on icons.
#   python make_game_icon.py   -> assets/store/GameIcon.png (512) + GameIcon_1024.png
import os
from PIL import Image, ImageEnhance

import thumb_post as tp

HERE = os.path.dirname(os.path.abspath(__file__))
CROP = (0.10, 0.17, 0.92, 0.99)  # left, top, right, bottom as fractions of the square render


def main():
    img = Image.open(os.path.join(HERE, "raw", "icon_greatwhite_raw.png")).convert("RGB")
    w, h = img.size
    box = (int(w * CROP[0]), int(h * CROP[1]), int(w * CROP[2]), int(h * CROP[3]))
    img = img.crop(box).resize((1024, 1024), Image.LANCZOS)
    img = ImageEnhance.Contrast(img).enhance(1.22)
    img = ImageEnhance.Color(img).enhance(1.3)
    img = tp.vignette(tp.bloom(img), (6, 28, 60))
    block = tp.title_block(1024)
    scale = (1024 * 0.36) / block.height
    block = block.resize((int(block.width * scale), int(block.height * scale)), Image.LANCZOS)
    out = img.convert("RGBA")
    out.alpha_composite(block, ((1024 - block.width) // 2, int(1024 * 0.035)))
    out = out.convert("RGB")
    out.save(os.path.join(HERE, "GameIcon_1024.png"))
    out.resize((512, 512), Image.LANCZOS).save(os.path.join(HERE, "GameIcon.png"))
    print("wrote GameIcon.png + GameIcon_1024.png")


if __name__ == "__main__":
    main()
