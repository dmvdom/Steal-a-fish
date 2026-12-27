"""All mini-game models -> files to upload, plus the script that puts them into the game. Uploads nothing.
    python assets/voxel/mini/export_mini.py        -> assets/models/VoxMini_01.glb ... + VoxMini_import.luau"""
import glob
import json
import os
import struct
import sys

import numpy as np

import voxmini as vm

MODELS = os.path.join(vm.VOXEL, "..", "models")
MAX_MESHES, MAX_BYTES = 640, 17_500_000


def lua(v):
    return "Vector3.new(" + ", ".join("%g" % (round(t, 4) + 0.0) for t in v) + ")"


def verify(path, man):
    """reads the file back: every mesh there, closed numbers, the size it should have"""
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    blob = b[28 + n:]
    assert struct.unpack("<I", b[8:12])[0] == len(b), "length of the file"
    names = set()
    for node in j["nodes"]:
        prim = j["meshes"][node["mesh"]]["primitives"][0]
        acc = j["accessors"][prim["attributes"]["POSITION"]]
        view = j["bufferViews"][acc["bufferView"]]
        v = np.frombuffer(blob, np.float32, acc["count"] * 3, view["byteOffset"]).reshape(-1, 3)
        ia = j["accessors"][prim["indices"]]
        idx = np.frombuffer(blob, np.uint32, ia["count"], j["bufferViews"][ia["bufferView"]]["byteOffset"])
        model, piece = node["name"].split("--")
        want = man[model][piece]
        assert np.isfinite(v).all() and idx.max() < len(v), node["name"]
        assert np.allclose(np.ptp(v, axis=0), want["size"], atol=2e-3), node["name"]
        assert len(idx) == want["tris"] * 3, node["name"]
        names.add(node["name"])
    assert len(names) == sum(len(m) for m in man.values()), "names"


def main():
    if not vm.check([]):
        raise SystemExit("not exported: a model breaks a rule")
    files, cur, count, size = [], {}, 0, 0
    for nm in vm.ORDER:
        d = vm.make(nm)
        n, b = len(d["meshes"]), sum(len(q) * 152 for q, _, _ in d["meshes"].values()) + len(d["meshes"]) * 1000
        if cur and (count + n > MAX_MESHES or size + b > MAX_BYTES):
            files.append(cur)
            cur, count, size = {}, 0, 0
        cur[nm] = d
        count, size = count + n, size + b
    files.append(cur)
    for old in glob.glob(os.path.join(MODELS, "VoxMini_[0-9][0-9].glb")):
        os.remove(old)
    rows = []
    for i, ms in enumerate(files, 1):
        path = os.path.join(MODELS, f"VoxMini_{i:02d}.glb")
        man = vm.vf.write_glb(path, {k: d["meshes"] for k, d in ms.items()})
        verify(path, man)
        print(f"VoxMini_{i:02d}.glb", len(ms), "models", sum(len(m) for m in man.values()), "meshes", os.path.getsize(path) // 1000, "kB, read back ok")
        for k, d in ms.items():
            parts = []
            for r in vm.rows(k, d):
                t = f'{{ {json.dumps(r["mesh"])}, {json.dumps(r["name"])}, {lua(r["at"])}, {lua(r["size"])}, {r["yaw"]:g}'
                parts.append(t + (", " + lua(r["joint"]) if "joint" in r else "") + " }")
            rows.append(f'\t["{k}"] = {{ file = {i}, {", ".join(parts)} }},')
    t = open(os.path.join(vm.HERE, "import_mini_template.luau"), encoding="utf8").read().replace("--ROWS--", "\n".join(rows))
    if len(t) > 190000:
        raise SystemExit("the import script is too long for Studio")
    open(os.path.join(MODELS, "VoxMini_import.luau"), "w", encoding="utf8", newline="\n").write(t)
    print("VoxMini_import.luau", len(t), "letters,", len(rows), "models,", sum(d["tris"] for f in files for d in f.values()), "triangles")


if __name__ == "__main__":
    sys.modules.setdefault("voxmini", vm)
    main()
