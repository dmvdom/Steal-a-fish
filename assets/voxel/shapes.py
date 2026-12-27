"""Gets the smooth shape of a fish out of the batch scripts in assets/blender (plain Python, no Blender) and keeps it in
assets/voxel/cache/<Fish>.npz, for voxfish.py to turn into voxels. Nose toward +Y, Z up.

    python assets/voxel/shapes.py fish_batch8a [Clownfish "Blue Tang" ...]     no names = every fish of that batch
    python assets/voxel/shapes.py glb                                          the old models of batch 1-3 nobody rebuilt
"""
import glob
import importlib
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CACHE = os.path.join(HERE, "cache")


def save(name, view, parts, src):
    """parts: { piece name: (points, triangles) }"""
    os.makedirs(CACHE, exist_ok=True)
    d = {"_meta": np.array(json.dumps({"view": view, "src": src, "parts": list(parts)}))}
    for i, (v, f) in enumerate(parts.values()):
        d[f"v{i}"], d[f"f{i}"] = np.asarray(v, np.float32), np.asarray(f, np.int32)
    tmp = os.path.join(CACHE, f"~{name}.npz")
    np.savez_compressed(tmp, **d)
    os.replace(tmp, os.path.join(CACHE, f"{name}.npz"))


def load(name):
    """view, { piece name: (points, triangles) }, source"""
    d = np.load(os.path.join(CACHE, f"{name}.npz"))
    m = json.loads(str(d["_meta"]))
    return m["view"], {p: (d[f"v{i}"].astype(float), d[f"f{i}"]) for i, p in enumerate(m["parts"])}, m["src"]


def from_script(batch, names):
    sys.path.insert(0, os.path.join(ROOT, "assets", "blender"))
    mod = importlib.import_module(batch)
    if batch == "fish_batch6":
        todo = [mod.make()]
    else:
        todo = names or list(mod.ALL)
    for n in todo:
        try:
            f = n if not isinstance(n, str) else mod.build([n])
            f = f[0] if isinstance(f, (list, tuple)) else f
            save(f.name, f.view, {k: (g.v, g.f) for k, g in f.parts.items()}, batch)
            print("ok", f.name, flush=True)
        except Exception as e:  # one broken fish must not stop the others
            print("FAILED", n, type(e).__name__, str(e)[:200], flush=True)


KIND = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}


def from_glb():
    have = {os.path.splitext(f)[0] for f in os.listdir(CACHE)}
    for path in sorted(glob.glob(os.path.join(ROOT, "assets", "models", "FishBatch[123]*.glb"))):
        b = open(path, "rb").read()
        n = struct.unpack("<I", b[12:16])[0]
        j, blob = json.loads(b[20:20 + n]), b[20 + n + 8:]

        def acc(i):
            a = j["accessors"][i]
            v = j["bufferViews"][a["bufferView"]]
            w = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
            return np.frombuffer(blob, KIND[a["componentType"]], a["count"] * w, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, w)

        fish = {}
        for nd in j["nodes"]:
            if "mesh" not in nd or "--" not in nd["name"]:
                continue
            name, piece = nd["name"].split("--", 1)
            q = nd.get("rotation", [0, 0, 0, 1])
            x, y, z, w = q
            rot = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
            for p in j["meshes"][nd["mesh"]]["primitives"]:
                v = acc(p["attributes"]["POSITION"]).astype(float) * np.array(nd.get("scale", [1, 1, 1]))
                v = v @ rot.T + np.array(nd.get("translation", [0, 0, 0]))
                v = np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)
                fish.setdefault(name, {})[piece] = (v, acc(p["indices"]).reshape(-1, 3).astype(np.int32))
        for name, parts in fish.items():
            if name not in have:
                eyes = [v[:, 1].mean() for k, (v, f) in parts.items() if k.startswith("Eye")]
                allv = np.concatenate([v for v, f in parts.values()])
                view = "side"
                save(name, view, parts, os.path.basename(path) + (" (nose back?)" if eyes and np.mean(eyes) < (allv[:, 1].min() + allv[:, 1].max()) / 2 else ""))
                print("glb", name, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "glb":
        from_glb()
    else:
        from_script(sys.argv[1], sys.argv[2:])
