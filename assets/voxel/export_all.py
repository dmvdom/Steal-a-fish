"""All pixel fish -> files to upload, plus the script that puts them into the game.
    python assets/voxel/export_all.py make <i> <of>     meshes of every <of>th fish -> out/meshes/<Fish>.pkl (run a few side by side)
    python assets/voxel/export_all.py pack              out/meshes -> assets/models/VoxFish_01.glb ... + VoxFish_import.luau"""
import glob
import json
import os
import pickle
import re
import sys

import voxfish as vf

ROOT = os.path.join(vf.HERE, "..", "..")
MESHES = os.path.join(vf.HERE, "out", "meshes")
MODELS = os.path.join(ROOT, "assets", "models")
MAX_PARTS, MAX_BYTES = 640, 17_500_000


def names():
    t = open(os.path.join(ROOT, "src", "shared", "Config.luau"), encoding="utf8").read()
    return [m.group(1) for m in re.finditer(r'\{ name = "([^"]+)",[^\n]*?rarity = "\w+", income = ', t)]


def make(i, of):
    os.makedirs(MESHES, exist_ok=True)
    tw = vf.tweaks()
    for nm in names()[i::of]:
        try:
            g = vf.make(nm, tw.get(nm, {}))
            with open(os.path.join(MESHES, nm + ".pkl"), "wb") as f:
                pickle.dump({"view": g.view, "tris": g.tris, "meshes": vf.fish_meshes(g)}, f)
        except Exception as e:  # say which one, go on
            print("FAILED", nm, repr(e), flush=True)
    print("made", i, "of", of, flush=True)


def lua(v):
    return json.dumps(v)


def pack():
    todo, missing = [], []
    for nm in names():
        p = os.path.join(MESHES, nm + ".pkl")
        if os.path.exists(p):
            todo.append((nm, pickle.load(open(p, "rb"))))
        else:
            missing.append(nm)
    files, cur, parts, size = [], {}, 0, 0
    for nm, d in todo:
        n, b = len(d["meshes"]), sum(len(q) * 152 for q, _, _ in d["meshes"].values())
        if cur and (parts + n > MAX_PARTS or size + b > MAX_BYTES):
            files.append(cur)
            cur, parts, size = {}, 0, 0
        cur[nm] = d["meshes"]
        parts, size = parts + n, size + b
    files.append(cur)
    for old in glob.glob(os.path.join(MODELS, "VoxFish_[0-9][0-9].glb")):
        os.remove(old)
    rows, views = [], {nm: d["view"] for nm, d in todo}
    for i, fish in enumerate(files, 1):
        man = vf.write_glb(os.path.join(MODELS, f"VoxFish_{i:02d}.glb"), fish)
        for nm, ps in man.items():
            body = ", ".join("{ %s, %s, %s }" % (lua(k), ", ".join("%g" % round(v, 3) for v in p["mid"]), ", ".join("%g" % round(v, 3) for v in p["size"])) for k, p in ps.items())
            rows.append(f"\t[{lua(nm)}] = {{ view = {lua(views[nm])}, file = {i}, {body} }},")
        print(f"VoxFish_{i:02d}.glb", len(fish), "fish", sum(len(p) for p in man.values()), "parts", os.path.getsize(os.path.join(MODELS, f"VoxFish_{i:02d}.glb")) // 1000, "kB")
    t = open(os.path.join(vf.HERE, "import_template.luau"), encoding="utf8").read()
    # a script in Studio holds at most 200000 letters, so the list is cut into pieces that each stand alone
    chunks, cur = [], []
    for r in rows:
        if sum(len(x) + 1 for x in cur) + len(r) > 170000:
            chunks.append(cur)
            cur = []
        cur.append(r)
    chunks.append(cur)
    for old in glob.glob(os.path.join(MODELS, "VoxFish_import*.luau")):
        os.remove(old)
    for i, c in enumerate(chunks, 1):
        open(os.path.join(MODELS, f"VoxFish_import{i}.luau"), "w", encoding="utf8", newline="\n").write(t.replace("--ROWS--", "\n".join(c)))
    print(len(todo), "fish,", sum(d["tris"] for _, d in todo), "triangles,", len(files), "files,", len(chunks), "import scripts; missing:", missing)


if __name__ == "__main__":
    if sys.argv[1] == "make":
        make(int(sys.argv[2]), int(sys.argv[3]))
    else:
        pack()
