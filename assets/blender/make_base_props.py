# Base props kit (2026-12-04): the claim sign on the front of every base and a compact Current
# Treadmill (+ its little upgrade board) to replace the old 13 x 28 block treadmill.
# Sunset Lagoon look: warm driftwood, sand cream, coral pink, sea-glass teal, brushed metal.
#
#   blender --background --factory-startup --python make_base_props.py -- "<assets folder>"
#
# Writes assets/models/BasePropsKit.glb (+ BasePropsKit_manifest.json, BasePropsKit_import.luau for
# Studio), src/shared/BaseProps.luau, assets/blender/BasePropsKit.blend and the preview
# assets/previews/BasePropsKit.png. Same conventions as make_reefs.py: Roblox coordinates,
# 1 unit = 1 stud, origin = bottom centre, front = -Z. Text is drawn in game: each sign lists a
# `face` rectangle (model space) where the game puts a SurfaceGui, and the treadmill lists the
# `belt` box the game turns into the runtime Belt part.
import bpy, math, random, json, os, sys
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROJECT = os.path.dirname(ROOT)
TAU = math.pi * 2
rng = random.Random(1204)

# Sunset Lagoon palette
DRIFT = (168, 128, 96)       # sun-bleached driftwood
DRIFT_D = (118, 84, 62)
CREAM = (250, 236, 210)
TEAL = (40, 180, 175)
TEAL_D = (25, 120, 125)
SEAGLASS = (130, 225, 205)
CORAL = (255, 122, 112)
CORAL_D = (220, 88, 96)
ROPE = (226, 200, 146)
ROCK = (196, 142, 120)
TEAK = (176, 122, 80)
METAL = (196, 200, 206)
RUBBER = (44, 46, 54)
GRIP = (52, 48, 60)
GLOW = (90, 255, 220)

ITEMS = []


def item(name, note, extra=None):
    m = bm.Model(name, note)
    ITEMS.append((m, {"id": name, "note": note, **(extra or {})}))
    return m


def obox(part, c, ax, ay, az):
    """Oriented box: centre c and three half-axis vectors (Roblox coords)."""
    c, ax, ay, az = Vector(c), Vector(ax), Vector(ay), Vector(az)
    vs = {}
    for i in (-1, 1):
        for j in (-1, 1):
            for k in (-1, 1):
                vs[(i, j, k)] = part.vv(c + ax * i + ay * j + az * k)
    quads = [((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)), ((-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)),
             ((-1, -1, -1), (-1, 1, -1), (1, 1, -1), (1, -1, -1)), ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)),
             ((-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1)), ((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1))]
    part._closed([part.f([vs[q] for q in quad]) for quad in quads])


def driftwood_post(part, x, z, h, r0=0.34, r1=0.26):
    pts, radii = [], []
    n = 6
    lean_x, lean_z = rng.uniform(-0.08, 0.08), rng.uniform(-0.05, 0.05)
    for i in range(n + 1):
        t = i / n
        pts.append((x + lean_x * t + rng.uniform(-0.03, 0.03), h * t, z + lean_z * t))
        radii.append((r0 + (r1 - r0) * t) * rng.uniform(0.93, 1.07))
    part.tube(pts, radii, segs=8, phase=rng.uniform(0, 1))


def lashing(part, x, z, y, r):
    pts = [(x + math.cos(a) * r, y + 0.09 * math.sin(a * 2), z + math.sin(a) * r) for a in [TAU * k / 10 for k in range(10)]]
    part.tube(pts, 0.065, segs=5, loop=True, up=(0, 1, 0))
    pts = [(x + math.cos(a) * r, y - 0.22 + 0.09 * math.sin(a * 2), z + math.sin(a) * r) for a in [TAU * k / 10 for k in range(10)]]
    part.tube(pts, 0.065, segs=5, loop=True, up=(0, 1, 0))


def framed_sign(name, note, w, h, post_h, bottom, face_inset=0.42):
    """Driftwood two-post sign with a sea-glass frame around a cream text panel facing -Z."""
    m = item(name, note)
    posts = m.part("Posts", DRIFT, "Wood")
    board = m.part("Board", DRIFT_D, "WoodPlanks")
    panel = m.part("Panel", CREAM, "SmoothPlastic")
    frame = m.part("Frame", TEAL, "SmoothPlastic")
    rope = m.part("Rope", ROPE, "Fabric")
    floats = m.part("Floats", SEAGLASS, "Glass", transparency=0.15)
    shell = m.part("Shell", CORAL, "SmoothPlastic")
    rocks = m.part("Rocks", ROCK, "Rock")
    px = w / 2 - 0.35
    for sx in (-1, 1):
        driftwood_post(posts, sx * px, 0.0, post_h)
        for k in range(3):
            a = rng.uniform(0, TAU)
            rocks.ico((sx * px + math.cos(a) * 0.5, 0.05, math.sin(a) * 0.45), rng.uniform(0.28, 0.42), 1,
                      scale=(1, 0.55, 1), jitter=0.2, rot=a)
        lashing(rope, sx * px, 0.0, bottom + h - 0.45, 0.37)
        lashing(rope, sx * px, 0.0, bottom + 0.75, 0.37)
        # sea-glass fishing float on each post top
        floats.ico((sx * px, post_h + 0.32, 0.0), 0.42, 2, jitter=0.0)
        rope.cyl((sx * px, post_h - 0.05, 0.0), (sx * px, post_h + 0.05, 0.0), 0.3, 0.3, segs=8)
    # plank board (three planks with small gaps) in front of the posts
    bz = -0.36
    depth = 0.3
    plank_h = h / 3
    for k in range(3):
        y0 = bottom + k * plank_h + 0.03
        board.cbox(rng.uniform(-0.05, 0.05), y0, bz, w, plank_h - 0.06, depth, cut=0.06, bevel=0.05)
    front = bz - depth / 2
    # cream panel + teal frame
    fw, fh = w - face_inset * 2, h - face_inset * 2
    fc = (0.0, bottom + h / 2, front - 0.04)
    obox(panel, fc, (fw / 2, 0, 0), (0, fh / 2, 0), (0, 0, 0.04))
    t = 0.2
    fz = front - 0.11
    obox(frame, (0, bottom + h - face_inset + t / 2 - 0.02, fz), (fw / 2 + t, 0, 0), (0, t / 2, 0), (0, 0, 0.11))
    obox(frame, (0, bottom + face_inset - t / 2 + 0.02, fz), (fw / 2 + t, 0, 0), (0, t / 2, 0), (0, 0, 0.11))
    for sx in (-1, 1):
        obox(frame, (sx * (fw / 2 + t / 2 - 0.02), bottom + h / 2, fz), (t / 2, 0, 0), (0, fh / 2, 0), (0, 0, 0.11))
    # scallop shell crest on top of the board
    bm.scallop_shell(shell, (0, bottom + h + 0.62, bz - 0.05), (1, 0, 0), (0, 0, -1), size=0.95 * min(1.0, w / 7))
    return m, {"center": [0.0, bottom + h / 2, front - 0.09], "size": [fw, fh]}


def claim_sign():
    m, face = framed_sign("ClaimSign", "Claim sign at the front of every base: two driftwood posts, a plank board with a "
                          "sea-glass frame around a cream text panel (the game writes CLAIM / the owner's name on `face`), "
                          "fishing floats on the posts and a coral scallop shell on top. Front = -Z.",
                          w=7.6, h=3.9, post_h=7.6, bottom=3.0)
    ITEMS[-1][1]["face"] = face


def treadmill_board():
    m, face = framed_sign("TreadmillBoard", "Small upgrade board beside the treadmill (same look as the claim sign, "
                          "the game writes the level / cost on `face`). Front = -Z.",
                          w=5.4, h=3.3, post_h=5.6, bottom=1.9, face_inset=0.34)
    ITEMS[-1][1]["face"] = face


def treadmill():
    m = item("Treadmill", "Compact Current Treadmill, about 5 x 11 x 4.3: teak deck with sea-glass side lips, a "
             "charcoal belt, coral motor hood at the front (-Z, the way you face while running), brushed metal "
             "uprights with foam handrails and a glowing sea-glass screen. The game puts the invisible runtime "
             "Belt part on `belt` (centre + size, model space) and slides neon chevrons along it.")
    deck = m.part("Deck", TEAK, "WoodPlanks")
    lips = m.part("Lips", TEAL, "SmoothPlastic")
    belt = m.part("BeltSkin", RUBBER, "Rubber")
    rollers = m.part("Rollers", METAL, "Metal")
    hood = m.part("Hood", CORAL, "SmoothPlastic")
    hood_d = m.part("HoodTrim", CORAL_D, "SmoothPlastic")
    metal = m.part("Uprights", METAL, "Metal")
    grips = m.part("Grips", GRIP, "Fabric")
    console = m.part("Console", TEAL_D, "SmoothPlastic")
    screen = m.part("Screen", GLOW, "Neon")
    feet = m.part("Feet", GRIP, "SmoothPlastic")
    shell = m.part("Shell", CREAM, "SmoothPlastic")

    W, z0, z1 = 4.6, -4.0, 5.6
    zc, L = (z0 + z1) / 2, z1 - z0
    for sx in (-1, 1):
        for zz in (z0 + 0.6, z1 - 0.6):
            feet.cbox(sx * (W / 2 - 0.5), 0.0, zz, 0.7, 0.2, 0.7, cut=0.2, bevel=0.05)
    deck.cbox(0, 0.18, zc, W, 0.5, L, cut=0.45, bevel=0.12)
    # side lips (where you'd stand off the belt)
    for sx in (-1, 1):
        lips.cbox(sx * (W / 2 - 0.27), 0.66, zc + 0.1, 0.5, 0.16, L - 0.5, cut=0.12, bevel=0.06)
    # belt + rear roller
    bw, blen = 3.5, L - 1.0
    belt.cbox(0, 0.66, zc + 0.15, bw, 0.1, blen, cut=0.08, bevel=0.03)
    rollers.cyl((-bw / 2 - 0.05, 0.6, z1 - 0.35), (bw / 2 + 0.05, 0.6, z1 - 0.35), 0.2, 0.2, segs=10)
    for sx in (-1, 1):
        rollers.cyl((sx * (W / 2 - 0.02), 0.45, z1 - 0.35), (sx * (W / 2 + 0.06), 0.45, z1 - 0.35), 0.17, 0.17, segs=10)
    # motor hood
    hood.cbox(0, 0.18, z0 - 0.45, W, 0.85, 1.6, cut=0.5, bevel=0.3)
    hood_d.cbox(0, 0.16, z0 - 0.45, W + 0.08, 0.16, 1.68, cut=0.52, bevel=0.0)
    bm.scallop_shell(shell, (0, 0.62, z0 - 1.27), (1, 0, 0), (0, 0, -1), size=0.55)
    # uprights rising from the hood, leaning back over the belt
    ux = W / 2 - 0.3
    top_y = 4.0
    for sx in (-1, 1):
        metal.tube([(sx * ux, 0.9, z0 - 0.6), (sx * ux, 2.0, z0 - 0.55), (sx * (ux - 0.05), 3.2, z0 - 0.35),
                    (sx * (ux - 0.1), top_y, z0 - 0.1)], 0.15, segs=8)
        # handrail back along the belt, foam grip on it
        rail = [(sx * (ux - 0.1), top_y - 0.3, z0 - 0.15), (sx * (ux - 0.05), top_y - 0.45, z0 + 0.6),
                (sx * ux, top_y - 0.55, z0 + 1.5), (sx * ux, top_y - 0.62, z0 + 2.1)]
        metal.tube(rail, 0.11, segs=8)
        grips.tube([(sx * ux, top_y - 0.47, z0 + 0.7), (sx * ux, top_y - 0.55, z0 + 1.5), (sx * ux, top_y - 0.6, z0 + 2.0)],
                   0.15, segs=8)
    metal.cyl((-ux, 2.4, z0 - 0.5), (ux, 2.4, z0 - 0.5), 0.1, 0.1, segs=8)
    # console tilted toward the runner (normal points +Z and up)
    tilt = math.radians(35)
    up = Vector((0, math.cos(tilt), math.sin(tilt) * -1))  # panel "height" direction leans back
    nrm = Vector((0, math.sin(tilt), math.cos(tilt)))      # faces the runner
    cc = Vector((0, top_y + 0.1, z0 - 0.15))
    obox(console, cc, (ux + 0.15, 0, 0), up * 0.55, nrm * 0.14)
    obox(screen, cc + nrm * 0.15, (1.0, 0, 0), up * 0.33, nrm * 0.02)
    for sx in (-1, 1):
        obox(screen, cc + nrm * 0.15 + Vector((sx * 1.55, 0, 0)), (0.22, 0, 0), up * 0.12, nrm * 0.02)
    ITEMS[-1][1]["belt"] = {"center": [0.0, 0.56, zc + 0.15], "size": [bw, 0.4, blen]}


# ---------------------------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------------------------
def shift(v, off):
    return [round(v[a] + off[a], 4) for a in range(len(v))]


def export_and_write():
    manifest = {"version": 1, "models": {}}
    layout_x = 0.0
    for model, info in ITEMS:
        empty = bpy.data.objects.new(model.name, None)
        bpy.context.scene.collection.objects.link(empty)
        mins, maxs = [1e9] * 3, [-1e9] * 3
        for p in model.parts:
            for vert in p.bm.verts:
                q = bm.B2R(vert.co)
                for a in range(3):
                    mins[a] = min(mins[a], q[a])
                    maxs[a] = max(maxs[a], q[a])
        off = [-(mins[0] + maxs[0]) / 2, -mins[1], -(mins[2] + maxs[2]) / 2]
        for p in model.parts:
            for vert in p.bm.verts:
                q = bm.B2R(vert.co)
                vert.co = bm.R2B(q[0] + off[0], q[1] + off[1], q[2] + off[2])
        mins = [mins[a] + off[a] for a in range(3)]
        maxs = [maxs[a] + off[a] for a in range(3)]
        if "face" in info:
            info["face"]["center"] = shift(info["face"]["center"], off)
        if "belt" in info:
            info["belt"]["center"] = shift(info["belt"]["center"], off)
        parts = {}
        for p in model.parts:
            obj = p.finish(empty)
            parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency,
                               "tris": sum(len(poly.vertices) - 2 for poly in obj.data.polygons)}
        manifest["models"][model.name] = {"bboxMin": [round(v, 4) for v in mins], "bboxMax": [round(v, 4) for v in maxs],
                                          "parts": parts, **{k: info[k] for k in ("face", "belt") if k in info}}
        info["bboxMin"], info["bboxMax"], info["parts"], info["empty"] = mins, maxs, parts, empty
        empty.location = bm.R2B(layout_x - mins[0], 0, 0)
        layout_x += maxs[0] - mins[0] + 3
        print("ITEM", model.name, "size", [round(maxs[a] - mins[a], 2) for a in range(3)],
              "tris", sum(v["tris"] for v in parts.values()), "maxpart", max(v["tris"] for v in parts.values()))
    models_dir = os.path.join(ROOT, "models")
    with open(os.path.join(models_dir, "BasePropsKit_manifest.json"), "w", newline="\n") as fh:
        json.dump(manifest, fh, indent=1)
    glb = os.path.join(models_dir, "BasePropsKit.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
    print("EXPORTED", glb)
    write_import(manifest)
    write_luau(manifest)


def write_import(manifest):
    """Studio import script (run with execute_luau in Edit after inserting the uploaded asset as
    ServerStorage.BasePropsKitImport): rebuilds clean templates into ServerStorage.BasePropsKit."""
    rows = []
    for name, mi in manifest["models"].items():
        ps = ",".join(f'["{s}"]={{c={{{d["color"][0]},{d["color"][1]},{d["color"][2]}}},m="{d["material"]}",t={d["transparency"]}}}'
                      for s, d in mi["parts"].items())
        mn, mx = mi["bboxMin"], mi["bboxMax"]
        rows.append(f"  {name}={{min={{{mn[0]},{mn[1]},{mn[2]}}},max={{{mx[0]},{mx[1]},{mx[2]}}},parts={{{ps}}}}},")
    body = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reef_import_body.luau")).read()
    first, rest = body.split("\n", 1)
    first = 'local KIT, IMPORT, ASSET = "BasePropsKit", "BasePropsKitImport", 80659913087815 -- uploaded 2026-12-04'
    rest = rest.replace('name ~= "ReefFloor"', "true").replace("Build ReefKit templates", "Build BasePropsKit templates")
    with open(os.path.join(ROOT, "models", "BasePropsKit_import.luau"), "w", newline="\n") as fh:
        fh.write("-- Written by assets/blender/make_base_props.py. Set ASSET below to the uploaded model's id first.\n")
        fh.write("local MANIFEST = {\n" + "\n".join(rows) + "\n}\n" + first + "\n" + rest)


def lua_num(x):
    return f"{x:g}"


def write_luau(manifest):
    L = [
        "-- Written by assets/blender/make_base_props.py: don't edit by hand, re-run the script.",
        "-- Base props kit (assets/models/BasePropsKit.glb): the claim sign, the compact treadmill and its",
        "-- upgrade board. In the place: templates are ServerStorage.BasePropsKit.<name> (pivot = bottom centre,",
        "-- front = -Z). size = bounding box in studs; face = { center, size } of the sign's text panel (model",
        "-- space, facing -Z); belt = { center, size } of the runtime Belt box. `spot` = where it goes on a",
        "-- base, relative to the centre of the plot's Floor at floor level ({ x, z }, front facing -Z).",
        "return {",
    ]
    spots = {"ClaimSign": (30, -48.2), "Treadmill": (0, 9), "TreadmillBoard": (-6.2, 3.6)}
    for name, mi in manifest["models"].items():
        mn, mx = mi["bboxMin"], mi["bboxMax"]
        L.append(f"\t{name} = {{")
        L.append(f"\t\tsize = {{ {', '.join(lua_num(round(mx[a] - mn[a], 2)) for a in range(3))} }},")
        L.append(f"\t\tparts = {{ {', '.join(json.dumps(s) for s in mi['parts'])} }},")
        for key in ("face", "belt"):
            if key in mi:
                d = mi[key]
                L.append(f"\t\t{key} = {{ center = {{ {', '.join(lua_num(v) for v in d['center'])} }}, "
                         f"size = {{ {', '.join(lua_num(round(v, 3)) for v in d['size'])} }} }},")
        sx, sz = spots[name]
        L.append(f"\t\tspot = {{ x = {lua_num(sx)}, z = {lua_num(sz)} }},")
        L.append("\t},")
    L.append("}")
    path = os.path.join(PROJECT, "src", "shared", "BaseProps.luau")
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("WROTE", path)


def render_preview():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = "STUDIO", "MATERIAL", True, True
    world = bpy.data.worlds.new("Sunset")
    world.color = (bm.srgb_to_lin(255) * 0.95, bm.srgb_to_lin(176), bm.srgb_to_lin(140))
    sc.world = world
    cam_data = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    total_w = sum(i["bboxMax"][0] - i["bboxMin"][0] + 3 for _, i in ITEMS)
    target = bm.R2B(total_w / 2, 3.0, 0)
    cam.location = bm.R2B(total_w / 2 - 9, 11, -24)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = 32
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.filepath = os.path.join(ROOT, "previews", "BasePropsKit.png")
    bpy.ops.render.render(write_still=True)
    # second angle from behind the treadmill (the runner's view of the console)
    tm = next(i for _, i in ITEMS if i["id"] == "Treadmill")
    c = tm["empty"].location
    cam.location = c + bm.R2B(5, 6, 10)
    cam.rotation_euler = ((c + bm.R2B(0, 2, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = 30
    sc.render.filepath = os.path.join(ROOT, "previews", "BasePropsKit_Treadmill.png")
    bpy.ops.render.render(write_still=True)
    print("PREVIEWS done")


def main():
    bm.clear_scene()
    claim_sign()
    treadmill()
    treadmill_board()
    export_and_write()
    render_preview()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "BasePropsKit.blend"))
    print("SAVED")


if __name__ == "__main__":
    main()
