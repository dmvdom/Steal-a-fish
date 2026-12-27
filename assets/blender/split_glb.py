"""Splits a GLB into smaller ones Roblox accepts: python split_glb.py in.glb out_prefix parts sep
Nodes whose names start with the same "<group><sep>" stay together. Roblox answered "Unknown Error" to a
file with 1223 meshes; 800 meshes / 70k triangles has always worked."""
import json, struct, sys


def read(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + n]), b[20 + n + 8:]


def pick(j, blob, keep):
    """A copy with only the root nodes in `keep` (and their children)."""
    out = {k: v for k, v in j.items() if k not in ("nodes", "meshes", "materials", "accessors", "bufferViews", "buffers", "scenes", "images", "textures")}
    data = bytearray()
    maps = {k: {} for k in ("nodes", "meshes", "materials", "accessors", "bufferViews", "images", "textures")}
    new = {k: [] for k in maps}

    def add(kind, i, make):
        if i not in maps[kind]:
            maps[kind][i] = len(new[kind])
            new[kind].append(None)
            new[kind][maps[kind][i]] = make(json.loads(json.dumps(j[kind][i])))
        return maps[kind][i]

    def view(v):
        at = v.get("byteOffset", 0)
        while len(data) % 4:
            data.append(0)
        v["byteOffset"], v["buffer"] = len(data), 0
        data.extend(blob[at:at + v["byteLength"]])
        return v

    def acc(a):
        if "bufferView" in a:
            a["bufferView"] = add("bufferViews", a["bufferView"], view)
        return a

    def image(i):
        i["bufferView"] = add("bufferViews", i["bufferView"], view)
        return i

    def tex(t):
        t["source"] = add("images", t["source"], image)
        return t

    def mat(m):
        def walk(o):
            for k, v in o.items():
                if isinstance(v, dict):
                    if k.endswith("Texture") and "index" in v:
                        v["index"] = add("textures", v["index"], tex)
                    walk(v)
        walk(m)
        return m

    def mesh(m):
        for p in m["primitives"]:
            p["attributes"] = {k: add("accessors", v, acc) for k, v in p["attributes"].items()}
            if "indices" in p:
                p["indices"] = add("accessors", p["indices"], acc)
            if "material" in p:
                p["material"] = add("materials", p["material"], mat)
        return m

    def node(n):
        if "mesh" in n:
            n["mesh"] = add("meshes", n["mesh"], mesh)
        if "children" in n:
            n["children"] = [add("nodes", c, node) for c in n["children"]]
        return n

    roots = [add("nodes", i, node) for i in keep]
    out["scenes"], out["scene"] = [{"name": "Scene", "nodes": roots}], 0
    out.update({k: v for k, v in new.items() if v})
    while len(data) % 4:
        data.append(0)
    out["buffers"] = [{"byteLength": len(data)}]
    return out, bytes(data)


def write(path, j, data):
    t = json.dumps(j, separators=(",", ":")).encode()
    t += b" " * (-len(t) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(t) + len(data)))
        f.write(struct.pack("<I4s", len(t), b"JSON") + t + struct.pack("<I4s", len(data), b"BIN\0") + data)


if __name__ == "__main__":
    src, prefix, parts, sep = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    j, blob = read(src)
    roots = j["scenes"][j.get("scene", 0)]["nodes"]
    groups = {}
    for i in roots:
        groups.setdefault(j["nodes"][i]["name"].split(sep)[0], []).append(i)
    order = sorted(groups, key=lambda g: -len(groups[g]))
    bins = [[] for _ in range(parts)]
    for g in order:  # biggest first into the emptiest file
        min(bins, key=lambda b: sum(len(groups[x]) for x in b)).append(g)
    for k, b in enumerate(bins, 1):
        out, data = pick(j, blob, [i for g in b for i in groups[g]])
        write(f"{prefix}_{k}.glb", out, data)
        print(f"{prefix}_{k}.glb", len(b), "groups", len(out["meshes"]), "meshes", len(data), "bytes:", ", ".join(b))
