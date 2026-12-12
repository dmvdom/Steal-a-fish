# Big Tank look tiers (tank tiers chat): the dressing that grows round the Big Tank as it levels up,
# semi-realistic box-mob style like the tank skins. Tier 1 is the bare tank (no model).
#
#   blender --background --factory-startup --python make_tank_tiers.py -- "<assets folder>"
#
# Writes assets/models/TankTiers.glb (+ TankTiers_manifest.json), assets/blender/TankTiers.blend and
# assets/previews/TankTiers.png. In the place the templates go to ServerStorage.TankTiers.TankTier<N>
# (server/TankTierService.luau builds a part version while they are missing).
#
# Tier space = skin space (make_tank_skins.py): origin is the plot floor top under the tank centre,
# front glass z -8.25 (faces -Z), glass box x -25..25, sand top y 3.45, rim y 21.45. The dressing
# must stay outside the glass box, except the upper tank / dome which sit on top of the rim.
# Parts named Lamp, Spot, JellyGlow, RingGlow, CrownGem, Glow get the tier's glow colour in game.
import bpy, math, random, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TAU = math.pi * 2
X1, ZF, ZB = 25.0, -8.25, 8.25
SAND, TOP = 3.45, 21.45
GLOWS = {2: (255, 140, 120), 3: (90, 220, 200), 4: (255, 210, 80), 5: (150, 120, 255), 6: (120, 240, 255)}
GOLD = (255, 200, 70)
PLINTH = {2: (225, 205, 160), 3: (200, 205, 210), 4: (240, 238, 230), 5: (55, 50, 80), 6: (30, 60, 110)}
CORALS = [(255, 110, 150), (255, 160, 70), (180, 110, 255), (255, 90, 90)]
MODELS = []


def tier_model(t):
    rng = random.Random(70 + t)
    m = bm.Model("TankTier%d" % t, "Big Tank tier %d dressing" % t)
    glow = GLOWS[t]
    gold = t >= 4
    stone_col = (70, 65, 100) if t >= 5 else (150, 150, 160)

    # plinth that grows each tier, stepped edge, trim band
    # stays inside x -32..32 (hatchery rows) and z >= -15.75 (the Workshop)
    w, zf, zb = 52 + t * 2, -(9.25 + t), 9.75
    d, zc = zb - zf, (zb + zf) / 2
    pl = m.part("TierPlinth", PLINTH[t], "Marble" if gold else "Slate", collide=True)
    pl.cbox(0, 0, zc, w, 0.6, d, cut=0.6, bevel=0.1)
    tr = m.part("Glow", glow, "Neon")
    tr.cbox(0, 0, zc, w + 0.8, 0.35, d + 0.8, cut=0.7, bevel=0.05)

    # rope swag along the front rim
    rope = m.part("Rope", (205, 170, 110), "Fabric")
    pts = []
    for k in range(41):
        x = -X1 + 2 * X1 * k / 40
        sag = 0.9 * abs(math.sin(k / 40 * math.pi * 5))
        pts.append((x, TOP + 0.3 - sag, ZF - 0.95))
    rope.tube(pts, [0.28] * len(pts), segs=6)

    # coral clumps at the front corners (more each tier)
    for sx in (-1, 1):
        for k in range(3 + t):
            a = k * 1.9
            r = 0.8 + (k % 3) * 0.45
            c = (sx * (28 + math.cos(a) * 1.8), 0.6 + r * 0.8 + (k % 2) * 1.2, -10 + math.sin(a) * 2)
            col = CORALS[(k + t) % len(CORALS)]
            cp = m.part("Coral%d" % ((k + t) % len(CORALS)), col, "Pebble")
            cp.ico(c, r, 1, scale=(1, 1.25, 1), jitter=0.18, rot=rng.uniform(0, TAU))
            for b in range(2):  # little branches
                ang = rng.uniform(0, TAU)
                p0 = (c[0], c[1] + r * 0.6, c[2])
                p1 = (c[0] + math.cos(ang) * r * 0.8, c[1] + r * 1.8, c[2] + math.sin(ang) * r * 0.8)
                cp.cyl(p0, p1, r * 0.28, r * 0.14, segs=5)

    # lantern posts at the front corners
    post = m.part("LampPost", (90, 70, 50), "Wood")
    cage = m.part("LampCage", GOLD if gold else (60, 50, 40), "Metal")
    lamp = m.part("Lamp", glow, "Neon")
    for sx in (-1, 1):
        x, z = sx * 31, -13.5
        post.cbox(x, 0.6, z, 0.7, 9, 0.7, cut=0.1, bevel=0.04)
        cage.cbox(x, 9.4, z, 2.2, 0.35, 2.2, cut=0.25, bevel=0.06)
        cage.cbox(x, 11.8, z, 2.2, 0.35, 2.2, cut=0.25, bevel=0.06)
        cage.cyl((x, 12.15, z), (x, 13.0, z), 1.0, 0.1, segs=6)
        lamp.cbox(x, 9.75, z, 1.6, 2.05, 1.6, cut=0.3, bevel=0.1)

    if t >= 3:
        stone = m.part("Tower", stone_col, "Slate", collide=True)
        cap = m.part("TowerCap", GOLD if gold else stone_col, "Foil" if gold else "Slate")
        for sx in (-1, 1):
            for z in (ZF, ZB):
                y, k = 0.4, 0
                while y < TOP + 1.5:
                    h = rng.uniform(1.8, 2.8)
                    h = min(h, TOP + 1.5 - y)
                    s = 3.0 - (k % 2) * 0.35
                    stone.cbox(sx * X1 + rng.uniform(-0.1, 0.1), y, z + rng.uniform(-0.1, 0.1), s, h - 0.08, s, cut=0.35, bevel=0.15, rot=rng.uniform(-0.05, 0.05))
                    y += h
                    k += 1
                cap.cbox(sx * X1, TOP + 1.9, z, 3.6, 0.8, 3.6, cut=0.4, bevel=0.15)
                if gold:
                    cap.ico((sx * X1, TOP + 3.1, z), 0.7, 1)
        # bubble columns
        base = m.part("BubbleBase", stone_col, "Slate", collide=True)
        tube = m.part("BubbleTube", (160, 225, 255), "Glass", 0.55)
        bcap = m.part("BubbleCap", GOLD if gold else stone_col, "Foil" if gold else "Slate")
        for sx in (-1, 1):
            x, z = sx * 29, -4
            base.cyl((x, 0.4, z), (x, 1.4, z), 1.7, 1.5, segs=10)
            tube.cyl((x, 1.4, z), (x, TOP + 0.4, z), 1.2, 1.2, segs=12)
            bcap.cyl((x, TOP + 0.4, z), (x, TOP + 1.2, z), 1.6, 1.4, segs=10)

    if t >= 4:
        g = m.part("GoldTrim", GOLD, "Foil")
        g.cbox(0, TOP + 0.9, ZF, 52, 0.45, 1.7, cut=0.15, bevel=0.05)
        for k in range(9):  # scallop shells along the trim
            bm.scallop_shell(g, (-20 + k * 5, TOP + 1.9, ZF - 0.9), (1, 0, 0), (0, 0, -1), size=0.8)
        ux, uy, uz, uh = 14, TOP + 0.5, 2.5, 7.0
        ub = m.part("UpperBase", GOLD, "Foil", collide=True)
        ub.cbox(0, uy, uz, ux * 2 + 1.6, 0.6, 10.6, cut=0.3, bevel=0.1)
        gl = m.part("Glass", (160, 225, 255), "Glass", 0.6, collide=True)
        gl.cbox(0, uy + 0.6, uz, ux * 2, uh, 9, cut=0.02, bevel=0.0)
        wt = m.part("UpperWater", (70, 180, 235), "SmoothPlastic", 0.82)
        wt.cbox(0, uy + 0.7, uz, ux * 2 - 0.6, uh - 0.8, 8.4, cut=0.02, bevel=0.0)
        fr = m.part("UpperFrame", GOLD, "Foil")
        for sx in (-1, 1):
            for dz in (-4.5, 4.5):
                fr.cbox(sx * ux, uy + 0.6, uz + dz, 0.8, uh + 0.6, 0.8, cut=0.1, bevel=0.05)
        fr.cbox(0, uy + 0.6 + uh, uz, ux * 2 + 0.8, 0.6, 9.8, cut=0.2, bevel=0.08)
        sp = m.part("SpotPost", (60, 60, 70), "Metal")
        spot = m.part("Spot", glow, "Neon")
        for sx in (-1, 1):
            for z in (-6.5,):
                sp.cbox(sx * 31, 0.4, z, 0.7, 8.4, 0.7, cut=0.1, bevel=0.04)
                spot.cyl((sx * 31, 8.8, z), (sx * 30.3, 8.9, z + 0.8), 0.75, 0.9, segs=8)

    if t >= 5:
        gw = m.part("Glow", glow, "Neon")
        for sx in (-1, 1):
            gw.cbox(sx * (X1 - 0.9), SAND, ZF - 0.85, 0.35, TOP - SAND + 1, 0.35, cut=0.05, bevel=0.0)
        gw.cbox(0, SAND - 0.35, ZF - 0.9, 51, 0.3, 0.3, cut=0.05, bevel=0.0)
        jp = m.part("JellyPost", (50, 45, 70), "Metal")
        jg = m.part("JellyGlow", glow, "Neon", 0.25)
        jt = m.part("JellyTentacle", glow, "Neon", 0.4)
        for sx in (-1, 1):
            for z in (-9, 3):
                x = sx * 31
                jp.cbox(x, 0.4, z, 0.5, 11, 0.5, cut=0.08, bevel=0.03)
                jg.ico((x, 12.4, z), 1.6, 2, scale=(1, 0.7, 1))
                for k in range(6):
                    a = k / 6 * TAU
                    pts = [(x + math.cos(a) * 1.0, 11.8, z + math.sin(a) * 1.0)]
                    for s in range(1, 5):
                        pts.append((x + math.cos(a + s * 0.4) * (1.0 - s * 0.12), 11.8 - s * 0.7, z + math.sin(a + s * 0.4) * (1.0 - s * 0.12)))
                    jt.tube(pts, [0.16, 0.14, 0.12, 0.09, 0.05], segs=4)

    if t >= 6:
        dome = m.part("Glass", (170, 235, 255), "Glass", 0.72)
        dome.ico((0, TOP + 5.5, 2.5), 1.0, 3, scale=(17, 9, 7))
        rg = m.part("RingGlow", glow, "Neon")
        for k in range(24):
            a = k / 24 * TAU
            rg.cbox(math.cos(a) * 17.3, TOP + 1.05, 2.5 + math.sin(a) * 7.3, 1.6, 0.5, 0.8, cut=0.1, bevel=0.03, rot=-a)
        cr = m.part("Crown", GOLD, "Foil")
        gem = m.part("CrownGem", glow, "Neon")
        hy = TOP + 6.2
        arc = [(math.cos(math.pi * k / 16) * 16, hy + math.sin(math.pi * k / 16) * 6, ZF - 0.6) for k in range(17)]
        cr.tube(arc, [0.55] * len(arc), segs=6)
        for k in range(-2, 3):
            y0 = hy + 5.4 - abs(k) * 1.6
            cr.cyl((k * 6, y0, ZF - 0.6), (k * 6, y0 + 2.4, ZF - 0.6), 0.5, 0.1, segs=6)
            gem.ico((k * 6, y0 + 2.9, ZF - 0.6), 0.5, 1)
    MODELS.append(m)
    return m


def export():
    manifest = {"version": 1, "models": {}}
    empties = []
    for idx, model in enumerate(MODELS):
        empty = bpy.data.objects.new(model.name, None)
        bpy.context.scene.collection.objects.link(empty)
        parts = {}
        mins, maxs = [1e9] * 3, [-1e9] * 3
        for p in model.parts:
            for vert in p.bm.verts:
                q = bm.B2R(vert.co)
                for a in range(3):
                    mins[a], maxs[a] = min(mins[a], q[a]), max(maxs[a], q[a])
        for p in model.parts:
            obj = p.finish(empty)
            parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency,
                               "collide": p.collide, "fidelity": p.fidelity,
                               "tris": sum(len(poly.vertices) - 2 for poly in obj.data.polygons)}
        manifest["models"][model.name] = {"bboxMin": [round(v, 4) for v in mins], "bboxMax": [round(v, 4) for v in maxs], "parts": parts}
        print("TIER", model.name, "parts", len(parts), "tris", sum(v["tris"] for v in parts.values()))
        empties.append((empty, bm.R2B(0, 0, idx * -60)))
    models_dir = os.path.join(ROOT, "models")
    with open(os.path.join(models_dir, "TankTiers_manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    for e, _ in empties:
        e.location = (0, 0, 0)
    bpy.ops.export_scene.gltf(filepath=os.path.join(models_dir, "TankTiers.glb"), export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
    for e, loc in empties:
        e.location = loc
    print("EXPORTED")


def preview():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = "STUDIO", "MATERIAL", True, True
    world = bpy.data.worlds.new("Sky")
    world.color = (0.55, 0.72, 0.85)
    sc.world = world
    cd = bpy.data.cameras.new("Cam")
    cd.type, cd.ortho_scale, cd.clip_end = "ORTHO", 340, 3000
    cam = bpy.data.objects.new("Cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    target = bm.R2B(0, 10, -150)
    cam.location = bm.R2B(-260, 170, -150 - 260)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = 2000, 1400
    sc.render.filepath = os.path.join(ROOT, "previews", "TankTiers.png")
    bpy.ops.render.render(write_still=True)


def main():
    bm.clear_scene()
    for t in range(2, 7):
        tier_model(t)
    export()
    preview()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "TankTiers.blend"))
    print("SAVED")


if __name__ == "__main__":
    main()
