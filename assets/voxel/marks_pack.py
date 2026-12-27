"""out/marks (made by marks.py) -> src/shared/FishMarks. No picture work, so it needs no slot."""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "marks")
SRC = os.path.join(HERE, "..", "..", "src", "shared", "FishMarks")
PATTERNS = ["spots", "stripes", "band", "saddle", "freckles", "mask", "patches", "chevrons", "barnacles"]


def names():
    t = open(os.path.join(HERE, "..", "..", "src", "shared", "Config.luau"), encoding="utf8").read()
    return [m.group(1) for m in re.finditer(r'\{ name = "([^"]+)",[^\n]*?rarity = "\w+", income = ', t)]


def pack():
    rows, big, skipped = [], 0, []
    for nm in names():
        p = os.path.join(OUT, nm + ".json")
        d = json.load(open(p)) if os.path.exists(p) else None
        if not d:
            print("without marks:", nm)
            continue
        def text(bs):
            t = ""
            for b in bs:
                if max(b) > 91 or min(b) < 0:  # past what one letter holds: the far end of a very long tail
                    skipped.append(nm)
                    continue
                t += "".join(chr(v + 35) for v in b)
            return t
        big = max(big, max(d["size"]))
        pats = ", ".join(json.dumps(text(d["pat"][k])) for k in PATTERNS)
        rows.append("\t[%s] = { %s, { %s }, { %s }, { %s }, { %s } }," % (
            json.dumps(nm), json.dumps(d["view"]), ", ".join(map(str, d["size"])), ", ".join(map(json.dumps, d["groups"])), ", ".join(map(json.dumps, d["colours"])), pats))
    os.makedirs(SRC, exist_ok=True)
    chunks, cur = [], []
    for r in rows:
        if sum(len(x) + 1 for x in cur) + len(r) > 170000:
            chunks.append(cur)
            cur = []
        cur.append(r)
    chunks.append(cur)
    for k, c in enumerate(chunks):
        with open(os.path.join(SRC, "ABCDEFGH"[k] + ".luau"), "w", encoding="utf8", newline="\n") as f:
            f.write("-- Written by assets/voxel/marks.py: where markings fit on each fish (FishLook reads this).\nreturn {\n" + "\n".join(c) + "\n}\n")
    print(len(rows), "fish", len(chunks), "files", sum(map(len, rows)), "letters, biggest", big, "left out", {n: skipped.count(n) for n in skipped})


if __name__ == "__main__":
    pack()
