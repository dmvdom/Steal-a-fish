"""All pixel eggs -> files to upload, plus the script that puts them into the game.
    python assets/voxel/export_eggs.py make [ocean lost ...]   meshes of these sets (default: every egg file) -> out/eggmeshes/<set>_<rarity>.pkl
    python assets/voxel/export_eggs.py pack                    out/eggmeshes -> assets/models/VoxEgg_01.glb ... + VoxEgg_import1.luau ..."""
import glob
import json
import os
import pickle
import sys

import voxegg as ve

vf = ve.vf
MESHES = os.path.join(ve.HERE, "out", "eggmeshes")
MODELS = os.path.join(ve.HERE, "..", "models")
MAX_PARTS, MAX_BYTES = 640, 17_500_000


def make(sets):
    os.makedirs(MESHES, exist_ok=True)
    for s, r in ve.ask(sets or [s for s in ve.SETS if os.path.exists(os.path.join(ve.HERE, "eggs", s + ".py"))]):
        key = f"{ve.SETS[s]}_{r}"
        out = os.path.join(MESHES, key + ".pkl")
        try:
            g = ve.make(s, r)
            _, bad = ve.test(g)
            if bad:
                raise ve.BadEgg(f"{s}:{r}: " + "; ".join(bad))
            ms, data = ve.bake(g)
            with open(out, "wb") as f:
                pickle.dump({"meshes": ms, "data": data, "tris": g.tris}, f)
            print("made", s, r, len(ms), "meshes", g.tris, "triangles", flush=True)
        except Exception as e:  # say which one, go on
            print("FAILED", s, r, e, flush=True)
            if os.path.exists(out):
                os.remove(out)  # never upload an older version of it by accident


def row(key, data, man, file):
    parts = []
    for p in data["parts"]:
        m = man[p["n"]]
        nums = ", ".join("%g" % round(v, 4) for v in (*m["mid"], *m["size"]))
        t = f'{{ {json.dumps(p["n"])}, "{p["name"]}", {-1 if p["piece"] is None else p["piece"]}, {nums}'
        if "spin" in p or p.get("skin"):
            p = {"spin": (0, 0, 0), "hub": (0, 0, 0), "bob": 0, **p}
            t += ", Vector3.new(%g, %g, %g), Vector3.new(%g, %g, %g), %g" % (*p["spin"], *p["hub"], p["bob"])
            t += ", true" if p.get("skin") else ""
        parts.append(t + " }")
    meta = ", ".join(f"{k} = {json.dumps(data[k])}" for k in ("light", "fx", "fxColor", "leaks", "cracks"))
    return f'\t["{key}"] = {{ file = {file}, {meta}, {", ".join(parts)} }},'


def pack():
    todo, missing = [], []
    for s, n in ve.SETS.items():
        for r in ve.RARITIES:
            p = os.path.join(MESHES, f"{n}_{r}.pkl")
            if os.path.exists(p):
                todo.append((f"{n}_{r}", pickle.load(open(p, "rb"))))
            else:
                missing.append(f"{s}:{r}")
    if not todo:
        raise SystemExit("nothing made yet")
    files, cur, parts, size = [], {}, 0, 0
    for key, d in todo:
        n, b = len(d["meshes"]), sum(len(q) * 152 for q, _, _ in d["meshes"].values()) + len(d["meshes"]) * 1000
        if cur and (parts + n > MAX_PARTS or size + b > MAX_BYTES):
            files.append(cur)
            cur, parts, size = {}, 0, 0
        cur[key] = d
        parts, size = parts + n, size + b
    files.append(cur)
    for old in glob.glob(os.path.join(MODELS, "VoxEgg_[0-9][0-9].glb")) + glob.glob(os.path.join(MODELS, "VoxEgg_import*.luau")):
        os.remove(old)
    rows = []
    for i, eggs in enumerate(files, 1):
        path = os.path.join(MODELS, f"VoxEgg_{i:02d}.glb")
        man = vf.write_glb(path, {k: d["meshes"] for k, d in eggs.items()})
        rows += [row(k, d["data"], man[k], i) for k, d in eggs.items()]
        count, kb = sum(len(p) for p in man.values()), os.path.getsize(path)
        print(f"VoxEgg_{i:02d}.glb", len(eggs), "eggs", count, "meshes", kb // 1000, "kB")
        if count > MAX_PARTS or kb > MAX_BYTES:
            raise SystemExit("too big to upload")
    t = open(os.path.join(ve.HERE, "import_eggs_template.luau"), encoding="utf8").read()
    # a script in Studio holds at most 200000 letters, so the list is cut into pieces that each stand alone
    chunks, cur = [], []
    for r in rows:
        if cur and sum(len(x) + 1 for x in cur) + len(r) > 170000:
            chunks.append(cur)
            cur = []
        cur.append(r)
    chunks.append(cur)
    for i, c in enumerate(chunks, 1):
        open(os.path.join(MODELS, f"VoxEgg_import{i}.luau"), "w", encoding="utf8", newline="\n").write(t.replace("--ROWS--", "\n".join(c)))
    print(len(todo), "eggs,", sum(d["tris"] for _, d in todo), "triangles standing,", len(files), "files,", len(chunks), "import scripts; missing:", ", ".join(missing) or "none")


if __name__ == "__main__":
    if sys.argv[1] == "make":
        make(sys.argv[2:])
    else:
        pack()
