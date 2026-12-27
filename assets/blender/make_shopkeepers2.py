# Two more shopkeepers, same blocky style as make_shopkeepers.py (our own characters).
# Units = studs, Roblox axes (front = -Z in here; once uploaded they face +Z, like the first five).
# Feet at y = 0, one mesh object per colour group, named <Keeper>_<Group>.
#
#   SmoothieKeeper  Sandy        - smoothie bar "Salty Seahorse" : a coral seahorse bartender, sunglasses pushed up,
#                                  flower lei, cocktail shaker in one fin, a lime smoothie in the other
#   MarketKeeper    Captain Gulp - fish market "Bait & Bubbles"  : a big pelican, orange pouch with a fish tail
#                                  sticking out, striped apron, straw boater with a pencil and a price tag
# A shop counter hides everything below y 3.4, so the detail sits above it.
#
#   python assets/blender/run_slot.py make_shopkeepers2.py [quick]        (quick = previews only)
#
# Writes assets/models/ShopkeepersKit2.glb, ShopkeepersKit2_manifest.json, ShopkeepersKit2_import.luau,
# assets/blender/Shopkeepers2.blend, assets/previews/Shopkeepers2_Sheet.png and Shopkeepers2_Counter.png.
# Nothing is uploaded by this script.
import bpy, bmesh, json, math, os, sys
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "quick" in argv
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
R2B = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # Roblox (x, y, z) -> Blender
DEG = math.radians
MAX_TRIS, MAX_PARTS, MAX_SIZE = 3000, 16, (4.6, 7.5, 3.2)


def v(x, y, z):
    return R2B @ Vector((x, y, z))


class Char:
    """one character: groups of boxes, each group one colour"""

    def __init__(self, name, title, colors):
        self.name, self.title, self.colors, self.bms = name, title, colors, {}
        self.frame = Matrix.Identity(4)  # boxes are placed in this frame (a turned head, a raised arm)
        self.flat = []  # boxes that stand straight: (group, min, max), for the flicker check

    def at(self, x=0, y=0, z=0, yaw=0, tilt=0, roll=0):
        """from now on: a frame of its own at this spot, degrees; at() goes back to the model"""
        self.frame = Matrix.Translation((x, y, z)) @ self.turn(DEG(yaw), DEG(tilt), DEG(roll)).to_4x4()

    @staticmethod
    def turn(yaw, tilt, roll):
        return Matrix.Rotation(yaw, 3, "Y") @ Matrix.Rotation(tilt, 3, "X") @ Matrix.Rotation(roll, 3, "Z")

    def box(self, g, size, centre, yaw=0, tilt=0, roll=0):
        assert g in self.colors, g
        bm = self.bms.setdefault(g, bmesh.new())
        m = self.frame @ Matrix.Translation(centre) @ self.turn(DEG(yaw), DEG(tilt), DEG(roll)).to_4x4()
        for vert in bmesh.ops.create_cube(bm, size=1.0)["verts"]:
            vert.co = v(*(m @ Vector((vert.co.x * size[0], vert.co.y * size[1], vert.co.z * size[2]))))
        if not (yaw or tilt or roll):
            f = tuple(round(x, 5) for row in self.frame for x in row)
            self.flat.append((g, f, [c - s / 2 for c, s in zip(centre, size)], [c + s / 2 for c, s in zip(centre, size)]))

    def level(self):
        """cut off what sticks out below the floor"""
        for bm in self.bms.values():
            for vert in bm.verts:
                vert.co.z = max(vert.co.z, 0)

    def slab(self, g, w, h, d, y, z=0.0, step=0.2):
        """a body slice with stepped corners: two crossed boxes"""
        self.box(g, (w, h, d - 2 * step), (0, y, z))
        self.box(g, (w - 2 * step, h, d), (0, y, z))

    def flicker(self):
        """faces of two colours in one plane, looking the same way: they would flicker in the game"""
        out = []
        for i, (ga, fa, la, ha) in enumerate(self.flat):
            for gb, fb, lb, hb in self.flat[i + 1:]:
                if ga == gb or fa != fb:
                    continue
                for ax in range(3):
                    rest = [a for a in range(3) if a != ax]
                    if any(min(ha[a], hb[a]) - max(la[a], lb[a]) < 0.03 for a in rest):
                        continue
                    if abs(la[ax] - lb[ax]) < 0.012 or abs(ha[ax] - hb[ax]) < 0.012:
                        mid = [round((max(la[a], lb[a]) + min(ha[a], hb[a])) / 2, 2) for a in range(3)]
                        out.append(f"{ga}/{gb} {'xyz'[ax]} near {mid}")
        return out

    def build(self):
        root = bpy.data.objects.new(self.name, None)
        bpy.context.scene.collection.objects.link(root)
        objs = []
        for g, bm in self.bms.items():
            bm.normal_update()
            assert bm.calc_volume(signed=True) > 0, f"{self.name}_{g} is inside out"
            seen = set()
            for start in bm.faces:  # and every box by itself
                if start in seen:
                    continue
                island, todo = set(), [start]
                while todo:
                    f = todo.pop()
                    if f not in island:
                        island.add(f)
                        todo += [n for e in f.edges for n in e.link_faces]
                seen |= island
                mid = sum((f.calc_center_median() for f in island), Vector()) / len(island)
                assert all((f.calc_center_median() - mid).dot(f.normal) > 0 for f in island), f"{self.name}_{g}: a box is inside out"
            me = bpy.data.meshes.new(f"{self.name}_{g}")
            bm.to_mesh(me)
            bm.free()
            c = self.colors[g]
            lin = tuple(x / 255 / 12.92 if x / 255 <= 0.04045 else ((x / 255 + 0.055) / 1.055) ** 2.4 for x in c[:3])
            mat = bpy.data.materials.new(f"M_{self.name}_{g}")
            mat.diffuse_color = (*lin, 1)
            mat.use_nodes = True
            bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            bsdf.inputs["Base Color"].default_value = (*lin, 1)
            metal = len(c) > 3 and c[3] == "Metal"
            bsdf.inputs["Roughness"].default_value = 0.35 if metal else 0.7
            bsdf.inputs["Metallic"].default_value = 0.35 if metal else 0.0
            me.materials.append(mat)
            o = bpy.data.objects.new(f"{self.name}_{g}", me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
            objs.append(o)
        return root, objs


# ------------------------------------------------------------------------------------------------ Sandy
def smoothie_keeper():
    c = Char("SmoothieKeeper", "Sandy", {
        "Coral": (255, 122, 84), "CoralDark": (226, 84, 62), "Belly": (255, 236, 200), "BellyLine": (240, 200, 150),
        "Fin": (255, 190, 70), "White": (250, 250, 246), "Eyes": (24, 24, 38), "Shades": (30, 176, 180),
        "Lens": (58, 44, 98), "Pink": (255, 92, 150), "Yellow": (255, 222, 72), "Leaf": (52, 158, 88),
        "Steel": (200, 210, 222, "Metal"), "Smoothie": (150, 232, 72), "Glass": (205, 240, 248), "Straw": (236, 62, 72),
    })
    # curled tail in place of legs: it leaves the belly, sweeps back and down, then rolls up in front
    path = [(0.16, 2.35), (0.52, 1.75), (0.66, 1.1), (0.36, 0.5), (-0.14, 0.38), (-0.62, 0.55), (-0.88, 0.96), (-0.8, 1.4),
            (-0.44, 1.56), (-0.16, 1.3)]
    c.at(0, 0, 0.1, yaw=42)
    for k in range(len(path) - 1):
        (z0, y0), (z1, y1) = path[k], path[k + 1]
        s = 1.25 - k * 0.105
        c.box("Coral" if k % 2 == 0 else "CoralDark", (s, math.hypot(z1 - z0, y1 - y0) + 0.26, s * 0.82 if k < 6 else s * 0.62),
              (0, (y0 + y1) / 2, (z0 + z1) / 2), tilt=math.degrees(math.atan2(z1 - z0, y1 - y0)))
    c.at()
    c.level()  # she stands flat on the curl
    # body: bony rings, wide at the belly and slim at the neck; cream plates down the front
    rings = [(2.3, 1.5, 1.3), (2.7, 1.9, 1.5), (3.1, 2.15, 1.65), (3.5, 2.2, 1.7), (3.9, 2.1, 1.6), (4.3, 1.8, 1.45), (4.7, 1.4, 1.25)]
    for k, (y, w, d) in enumerate(rings):
        c.slab("Coral", w, 0.4, d, y, 0.1)
        if k % 2:
            c.box("CoralDark", (w + 0.18, 0.18, d - 0.5), (0, y + 0.02, 0.1))  # ring ridge on the sides
        front = 0.1 - d / 2
        c.box("Belly", (w * 0.62, 0.3, 0.3), (0, y - 0.03, front + 0.02))
        c.box("BellyLine", (w * 0.56, 0.32, 0.2), (0, y, front + 0.03))
    c.box("Coral", (1.15, 0.9, 1.05), (0, 5.15, 0.1))  # neck
    # little back fin, a golden fan with dark rays
    for k, (y, h, z) in enumerate(((4.5, 0.4, 1.02), (4.1, 0.42, 1.2), (3.68, 0.42, 1.28), (3.26, 0.42, 1.16), (2.86, 0.38, 1.0))):
        c.box("Fin", (0.2, h, 0.62), (0, y, z), tilt=(k - 2) * 7)
    # flower lei round the neck
    for k in range(9):
        a = 2 * math.pi * k / 9 + math.pi / 2
        x, z = 0.98 * math.cos(a), 0.1 - 0.86 * math.sin(a)
        y = 4.82 - 0.2 * math.sin(a)
        col = ("Pink", "Yellow", "White")[k % 3]
        heart = "Yellow" if col != "Yellow" else "Pink"
        yaw = math.degrees(math.atan2(math.cos(a), math.sin(a))) * -1
        c.at(x, y, z, yaw=yaw, tilt=8)
        c.box(col, (0.5, 0.2, 0.2), (0, 0, 0))
        c.box(col, (0.2, 0.5, 0.21), (0, 0, 0))
        c.box(heart, (0.23, 0.23, 0.14), (0, 0, -0.09))
        c.box("Leaf", (0.36, 0.2, 0.12), (0.27, -0.14, 0.06), roll=35)
    # right fin up high, shaking the cocktail shaker
    c.at()
    c.box("Coral", (0.62, 1.25, 0.66), (1.22, 4.36, -0.1), roll=-52)
    c.box("Coral", (0.56, 1.15, 0.6), (1.78, 5.02, -0.3), roll=-6, tilt=-12)
    for k in range(3):  # elbow frill
        c.at(1.68, 4.6, 0.02, roll=14 + 23 * k)
        c.box("Fin", (0.24, 0.6, 0.16 + 0.01 * k), (0, -0.32, 0))
    c.at(1.7, 5.98, -0.5, roll=14, tilt=-8)
    c.box("CoralDark", (0.74, 0.5, 0.74), (0, -0.28, 0.06))  # mitt round it
    c.box("CoralDark", (0.2, 0.34, 0.24), (-0.36, 0.02, -0.18))  # thumb
    c.box("Steel", (0.56, 1.0, 0.56), (0, 0.1, 0))
    c.box("Shades", (0.62, 0.14, 0.62), (0, 0.42, 0))
    c.box("Steel", (0.68, 0.24, 0.68), (0, 0.66, 0))
    c.box("Steel", (0.5, 0.26, 0.5), (0, 0.9, 0))
    c.box("Steel", (0.28, 0.2, 0.28), (0, 1.1, 0))
    # left fin held out with the smoothie
    c.at()
    c.box("Coral", (0.62, 1.15, 0.66), (-1.2, 4.24, -0.15), roll=48)
    c.box("Coral", (0.56, 1.0, 0.58), (-1.62, 4.02, -0.6), tilt=62)
    for k in range(3):
        c.at(-1.56, 4.12, 0.02, roll=-22 - 24 * k)
        c.box("Fin", (0.24, 0.56, 0.16 + 0.01 * k), (0, -0.3, 0))
    c.at(-1.62, 4.2, -1.0, roll=4)
    c.box("CoralDark", (0.6, 0.42, 0.56), (0, -0.05, 0.12))
    c.box("CoralDark", (0.22, 0.24, 0.3), (0.3, 0.06, -0.12))
    c.box("Glass", (0.6, 0.1, 0.6), (0, -0.42, -0.04))  # foot and stem
    c.box("Glass", (0.2, 0.5, 0.2), (0, -0.14, -0.1))
    c.box("Smoothie", (0.56, 0.3, 0.56), (0, 0.28, -0.04))
    c.box("Smoothie", (0.74, 0.56, 0.74), (0, 0.68, -0.04))
    c.box("Glass", (0.86, 0.12, 0.86), (0, 0.98, -0.04))
    c.box("White", (0.64, 0.2, 0.64), (0, 1.08, -0.04))  # foam
    c.box("Straw", (0.13, 0.34, 0.13), (-0.04, 1.32, 0.06), roll=9)
    c.box("White", (0.13, 0.2, 0.13), (-0.081, 1.58, 0.06), roll=9)
    c.box("Straw", (0.13, 0.24, 0.13), (-0.116, 1.8, 0.06), roll=9)
    c.at(-1.95, 5.22, -1.16, roll=24)  # orange slice on the rim, with its segments
    c.box("Fin", (0.56, 0.36, 0.12), (0, 0, 0))
    c.box("Fin", (0.36, 0.56, 0.121), (0, 0, 0))
    c.box("Yellow", (0.4, 0.26, 0.17), (0, 0, 0))
    c.box("Yellow", (0.26, 0.4, 0.171), (0, 0, 0))
    # head, turned toward her smoothie so the long thin snout shows from the front
    c.at(0, 5.42, 0.2, yaw=40, roll=-2)
    c.slab("Coral", 1.62, 1.3, 1.35, 0.64, 0, 0.16)
    c.box("Coral", (1.3, 0.24, 1.0), (0, 1.38, 0.02))
    c.box("Coral", (0.72, 0.56, 0.4), (0, 0.36, -0.78))  # the snout: a root, a slim tube, a little trumpet
    c.box("CoralDark", (0.46, 0.12, 0.3), (0, 0.68, -0.76))
    c.box("Coral", (0.4, 0.36, 1.2), (0, 0.36, -1.44))
    c.box("CoralDark", (0.45, 0.41, 0.12), (0, 0.36, -1.18))
    c.box("CoralDark", (0.45, 0.41, 0.12), (0, 0.36, -1.5))
    c.box("CoralDark", (0.52, 0.48, 0.2), (0, 0.36, -2.02))
    c.box("Eyes", (0.3, 0.12, 0.06), (0, 0.3, -2.11))
    for sx in (-1, 1):
        c.box("White", (0.5, 0.62, 0.1), (sx * 0.5, 0.82, -0.68))
        c.box("Eyes", (0.32, 0.46, 0.08), (sx * 0.46, 0.8, -0.74))
        c.box("White", (0.13, 0.15, 0.06), (sx * 0.46 + 0.07, 0.93, -0.77))
        c.box("Pink", (0.28, 0.18, 0.08), (sx * 0.62, 0.32, -0.67))  # cheeks
        # ear fins
        for k in range(3):
            c.box("Fin", (0.5 - k * 0.08, 0.18, 0.14), (sx * (0.97 + 0.02 * k), 0.78 - k * 0.22, 0.22), roll=sx * (28 - k * 24))
        # sunglasses pushed up on her forehead
        c.box("Shades", (0.78, 0.48, 0.16), (sx * 0.42, 1.42, -0.64), tilt=24)
        c.box("Lens", (0.6, 0.33, 0.1), (sx * 0.42, 1.405, -0.705), tilt=24)
        c.box("White", (0.1, 0.24, 0.06), (sx * 0.42 + 0.14, 1.4, -0.75), tilt=24, roll=-24)
        c.box("Shades", (0.1, 0.14, 0.9), (sx * 0.84, 1.26, -0.2))
    c.box("Shades", (0.2, 0.16, 0.14), (0, 1.48, -0.64), tilt=24)
    # coronet
    c.box("CoralDark", (0.8, 0.22, 0.7), (0, 1.52, 0.12))
    c.box("Fin", (0.26, 0.55, 0.26), (0, 1.74, 0.12))
    for sx in (-1, 1):
        c.box("Fin", (0.22, 0.42, 0.22), (sx * 0.3, 1.7, 0.12), roll=sx * -22)
    c.box("Fin", (0.2, 0.5, 0.3), (0, 1.36, 0.66), tilt=30)
    c.box("Fin", (0.2, 0.42, 0.28), (0, 0.9, 0.82), tilt=12)
    c.at()
    return c


# ------------------------------------------------------------------------------------------------ Captain Gulp
def market_keeper():
    c = Char("MarketKeeper", "Captain Gulp", {
        "Feather": (248, 248, 244), "FeatherGrey": (206, 214, 224), "WingTip": (62, 68, 88), "Beak": (255, 200, 66),
        "Pouch": (255, 138, 38), "PouchLine": (232, 100, 26), "Face": (255, 176, 160), "Eyes": (24, 24, 38),
        "Teal": (24, 158, 160), "Cream": (255, 244, 220), "Straw": (238, 204, 118), "StrawDark": (212, 168, 82),
        "Band": (214, 56, 62), "Fish": (58, 132, 232), "FishDark": (34, 88, 184), "Pencil": (255, 220, 60),
    })
    zb = 0.45  # the body stands back, the beak needs the room in front
    # webbed feet
    for sx in (-1, 1):
        c.box("Pouch", (0.5, 0.7, 0.5), (sx * 0.65, 0.5, zb))
        c.box("Pouch", (0.95, 0.26, 0.9), (sx * 0.65, 0.13, zb - 0.35))
        for tx in (-0.33, 0, 0.33):
            c.box("Pouch", (0.26, 0.2, 0.4), (sx * 0.65 + tx, 0.1, zb - 0.95))
    # big pear-shaped body, stubby tail
    body = [(1.0, 0.5, 2.5, 1.6), (1.55, 0.6, 3.0, 1.9), (2.15, 0.6, 3.15, 2.0), (2.75, 0.6, 3.1, 2.0), (3.35, 0.6, 2.95, 1.9),
            (3.9, 0.5, 2.7, 1.75), (4.35, 0.4, 2.3, 1.55), (4.7, 0.3, 1.8, 1.35)]
    for y, h, w, d in body:
        c.slab("Feather", w, h, d, y, zb, 0.24)
    for k in (-1, 0, 1):
        c.box("FeatherGrey" if k else "Feather", (0.5, 0.24, 0.5), (k * 0.45, 1.3, zb + 0.82), tilt=-24, yaw=k * 14)
    # apron: teal and cream stripes that follow the belly, a strap over each shoulder, a waist band
    for y0, y1, w, front in ((0.93, 1.82, 2.46, -0.54), (1.82, 3.02, 2.58, -0.6), (3.02, 3.62, 2.4, -0.55), (3.62, 4.12, 2.1, -0.47),
                             (4.12, 4.5, 1.75, -0.37)):
        n = 7
        s = w / n
        for k in range(n):
            c.box("Teal" if k % 2 == 0 else "Cream", (s, y1 - y0, 0.16), ((k - 3) * s, (y0 + y1) / 2, front))
    c.slab("Teal", 3.24, 0.3, 2.12, 2.95, zb, 0.27)
    for sx in (-1, 1):  # tied in a bow at the back
        c.box("Teal", (0.5, 0.32, 0.12), (sx * 0.3, 2.98, zb + 1.06), roll=sx * 16)
        c.box("Teal", (0.18, 0.6, 0.1), (sx * 0.16, 2.6, zb + 1.04), roll=sx * 10)
    c.box("Cream", (1.0, 0.62, 0.1), (0.45, 2.3, -0.73))  # pocket
    c.box("Teal", (1.08, 0.12, 0.14), (0.45, 2.58, -0.735))
    for sx in (-1, 1):
        c.box("Teal", (0.3, 0.95, 0.16), (sx * 0.86, 4.55, -0.18), tilt=32)
        c.box("Beak", (0.24, 0.24, 0.12), (sx * 0.8, 4.28, -0.49))  # brass button
    # neck and head
    c.box("Feather", (1.3, 0.9, 1.1), (0, 5.05, zb + 0.02))
    # wing on the hip: shoulder, elbow out, dark tips on the waist
    c.box("Feather", (0.62, 1.35, 0.95), (-1.46, 4.02, zb), roll=-48)
    c.box("FeatherGrey", (0.5, 1.2, 0.85), (-1.76, 3.36, zb - 0.12), roll=30)
    for k in range(3):
        c.box("WingTip", (0.3, 0.62, 0.24), (-1.52, 2.82, zb - 0.42 + k * 0.27), roll=48)
    # wing held up with the catch of the day
    c.box("Feather", (0.62, 1.3, 0.95), (1.4, 4.42, zb - 0.1), roll=-46)
    c.box("FeatherGrey", (0.52, 1.0, 0.8), (1.86, 4.98, zb - 0.3), roll=2, tilt=-14)
    c.at(1.73, 5.36, -0.16, roll=-4)
    for k in range(3):
        c.box("WingTip", (0.2, 0.42, 0.62), (-0.26 + k * 0.26, 0.06, -0.02), roll=(1 - k) * 10)
    # the fish: nose up, seen from the side
    c.box("Fish", (0.62, 1.1, 0.34), (0, 0.98, -0.1))
    c.box("Fish", (0.44, 1.46, 0.34), (0, 1.0, -0.1))
    c.box("Cream", (0.2, 0.9, 0.38), (-0.24, 0.96, -0.1))
    c.box("FishDark", (0.2, 0.55, 0.2), (0.38, 0.95, -0.1))
    c.box("FishDark", (0.72, 0.1, 0.42), (0, 1.28, -0.1))
    c.box("FishDark", (0.3, 0.24, 0.12), (-0.02, 0.86, -0.28), roll=30)
    c.box("Cream", (0.2, 0.2, 0.06), (0.06, 1.48, -0.28))
    c.box("Eyes", (0.11, 0.11, 0.06), (0.06, 1.49, -0.3))
    for sx in (-1, 1):
        c.box("FishDark", (0.24, 0.56, 0.18), (sx * 0.17, -0.36, -0.1), roll=sx * 28)
    # head turned aside, so the famous beak shows from the front
    c.at(0, 5.14, zb - 0.02, yaw=41)
    c.slab("Feather", 1.6, 1.3, 1.4, 0.65, 0, 0.16)
    c.box("Feather", (0.5, 0.4, 0.3), (0, 0.3, 0.8), tilt=24)  # ruff at the back
    c.box("Feather", (0.34, 0.36, 0.26), (0, 0.75, 0.82), tilt=-20)
    for sx in (-1, 1):
        c.box("Face", (0.62, 0.66, 0.1), (sx * 0.5, 0.78, -0.72))
        c.box("Eyes", (0.32, 0.42, 0.08), (sx * 0.47, 0.78, -0.78))
        c.box("Feather", (0.12, 0.14, 0.06), (sx * 0.47 + 0.07, 0.89, -0.81))
        c.box("Feather", (0.6, 0.16, 0.18), (sx * 0.5, 1.12, -0.76), roll=sx * -10)  # brows
        for k in range(3):  # ruffled cheek feathers
            c.box("Feather", (0.14, 0.34, 0.24), (sx * 0.8, 0.08 + 0.1 * k, -0.24 + 0.27 * k), tilt=14)
    # the beak: a long bill with a hooked tip, and the huge pouch hanging under it like a full bag
    c.box("Beak", (0.8, 0.34, 0.9), (0, 0.5, -1.04))
    c.box("Beak", (0.64, 0.3, 0.8), (0, 0.45, -1.75), tilt=-3)
    c.box("Beak", (0.5, 0.26, 0.5), (0, 0.4, -2.2), tilt=-4)
    c.box("PouchLine", (0.36, 0.46, 0.16), (0, 0.26, -2.4))
    c.box("Pouch", (1.0, 0.36, 0.6), (0, 0.2, -0.94))
    for d, w, h, z in ((0.55, 1.1, 1.0, -0.98), (0.45, 1.24, 1.22, -1.32), (0.4, 1.08, 1.0, -1.66), (0.34, 0.84, 0.62, -1.96), (0.3, 0.56, 0.34, -2.22)):
        c.box("Pouch", (w, h, d), (0, 0.34 - h / 2, z))
    for w, h, z in ((1.16, 0.62, -0.98), (1.3, 0.84, -1.34), (1.14, 0.66, -1.68)):  # stretch marks
        c.box("PouchLine", (w, h, 0.09), (0, 0.16 - h / 2, z))
    # somebody's tail still sticking out of the corner of it
    c.at(*(c.frame @ Vector((-0.42, 0.42, -1.3))), yaw=41, roll=42)
    c.box("Fish", (0.42, 0.7, 0.28), (0, 0.22, 0))
    c.box("FishDark", (0.46, 0.1, 0.32), (0, 0.4, 0))
    for t in (-1, 1):
        c.box("FishDark", (0.25, 0.6, 0.18), (t * 0.18, 0.78, 0), roll=t * -30)
    # straw boater, a bit crooked, with a pencil and a price tag in the band
    c.at(0, 6.4, zb - 0.12, yaw=41, roll=5)
    c.slab("Straw", 2.15, 0.16, 1.95, 0.06, 0, 0.3)
    c.slab("StrawDark", 1.62, 0.1, 1.5, 0.18, 0, 0.2)
    c.slab("Band", 1.56, 0.28, 1.44, 0.35, 0, 0.2)
    c.slab("Straw", 1.5, 0.36, 1.38, 0.64, 0, 0.2)
    c.slab("StrawDark", 1.3, 0.05, 1.18, 0.82, 0, 0.2)
    c.box("Cream", (0.46, 0.5, 0.06), (-0.36, 0.42, -0.77), roll=-10)
    c.box("Band", (0.24, 0.07, 0.04), (-0.35, 0.47, -0.8), roll=-10)
    c.box("Band", (0.24, 0.07, 0.04), (-0.38, 0.33, -0.8), roll=-10)
    c.box("Pencil", (0.13, 0.7, 0.13), (0.84, 0.46, -0.2), roll=-10, tilt=-12)
    c.box("Face", (0.135, 0.14, 0.135), (0.914, 0.87, -0.287), roll=-10, tilt=-12)
    c.at()
    return c


# ------------------------------------------------------------------------------------------------ files
def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("WROTE", os.path.relpath(path, ROOT))


def measure(objs):
    lo, hi = [1e9] * 3, [-1e9] * 3
    for o in objs:
        for p in o.data.vertices:
            r = R2B.transposed() @ p.co
            lo, hi = [min(a, b) for a, b in zip(lo, r)], [max(a, b) for a, b in zip(hi, r)]
    return lo, hi


IMPORT = '''-- Written by assets/blender/make_shopkeepers2.py. Run in Studio (Edit) after inserting the uploaded
-- ShopkeepersKit2.glb as ServerStorage.ShopkeepersKit2Import. Puts SmoothieKeeper and MarketKeeper into the
-- existing ServerStorage.ShopkeepersKit (pivot = bottom centre, facing +Z of the pivot, like the first five)
-- and leaves every other model in there alone. Safe to run again: it replaces only its own two models.
-- keeper|size|part=r,g,b,material,sx,sy,sz,px,py,pz;...   (part size and place in studs, as it must stand: facing +Z)
local MANIFEST = [==[
@@LINES@@
]==]
local SS = game:GetService("ServerStorage")
local src = SS:FindFirstChild("ShopkeepersKit2Import")
assert(src, "ServerStorage.ShopkeepersKit2Import missing")
local kit = SS:FindFirstChild("ShopkeepersKit")
assert(kit, "ServerStorage.ShopkeepersKit missing: open the right place first")
local others = {}
for _, m in kit:GetChildren() do
	others[m] = true
end

local found = {}
for _, d in src:GetDescendants() do
	if d:IsA("MeshPart") then
		found[d.Name] = d
	end
end

local FLIP = CFrame.Angles(0, math.pi, 0)
local report, clean = {}, 0
local function say(...)
	table.insert(report, string.format(...))
end

for line in MANIFEST:gmatch("[^\\n]+") do
	local name, want, list = line:match("^(.-)|(.-)|(.+)$")
	local bad = 0
	local parts, frame = {}, nil
	for item in list:gmatch("[^;]+") do
		local part, spec = item:match("^(.-)=(.+)$")
		local s = spec:split(",")
		local p = found[part]
		if not p then
			say("NO PART %s", part)
			bad += 1
			continue
		end
		frame = frame or p.CFrame.Rotation -- every part of the import has the same turn: take it out
		table.insert(parts, {
			src = p,
			color = Color3.fromRGB(tonumber(s[1]), tonumber(s[2]), tonumber(s[3])),
			material = (Enum.Material :: any)[s[4]],
			size = Vector3.new(tonumber(s[5]), tonumber(s[6]), tonumber(s[7])),
			at = Vector3.new(tonumber(s[8]), tonumber(s[9]), tonumber(s[10])),
			cf = frame:Inverse() * p.CFrame,
		})
	end
	if #parts == 0 then
		say("MISSING %s", name)
		continue
	end
	-- where every part must be, against where it is: as imported, or turned half round?
	local function off(turn)
		local sum, shift = 0, nil
		for _, e in parts do
			shift = shift or e.at - (turn * e.cf).Position
			sum += ((turn * e.cf).Position + shift - e.at).Magnitude
		end
		return sum / #parts, shift
	end
	local straight, shift = off(CFrame.identity)
	local turned, shiftTurned = off(FLIP)
	local turn = CFrame.identity
	if turned < straight then
		turn, shift, straight = FLIP, shiftTurned, turned
	end
	if straight > 0.05 then
		say("PLACE %s: parts are %.2f studs off on average", name, straight)
		bad += 1
	end
	local tpl = Instance.new("Model")
	tpl.Name = name
	for _, e in parts do
		if (e.src.Size - e.size).Magnitude > 0.06 then
			say("SIZE %s is %s, should be %s", e.src.Name, tostring(e.src.Size), tostring(e.size))
			bad += 1
		end
		local np = e.src:Clone()
		for _, c in np:GetChildren() do
			c:Destroy()
		end
		np.CFrame = turn * e.cf + shift
		np.Color = e.color
		np.Material = e.material
		np.Transparency = 0
		np.Anchored = true
		np.CanCollide = false
		np.CanTouch = false
		np.CanQuery = false
		pcall(function()
			np.CollisionFidelity = Enum.CollisionFidelity.Box
		end)
		np.Parent = tpl
	end
	tpl.WorldPivot = CFrame.new()
	local was = kit:FindFirstChild(name)
	if was then
		others[was] = nil
		was:Destroy()
	end
	tpl.Parent = kit
	-- facing: the eyes are in front (+Z) of the middle of the model
	local eyes = tpl:FindFirstChild(name .. "_Eyes")
	if eyes and eyes.Position.Z <= 0 then
		say("FACING %s looks to -Z, it must be +Z", name)
		bad += 1
	end
	local box, size = tpl:GetBoundingBox()
	if math.abs(box.Position.Y - size.Y / 2) > 0.05 then
		say("FEET %s: bottom at %.2f, must be 0", name, box.Position.Y - size.Y / 2)
		bad += 1
	end
	say("%s: %d parts, size %.2f x %.2f x %.2f (should be %s), %s", name, #parts, size.X, size.Y, size.Z, want, if bad == 0 then "clean" else bad .. " PROBLEMS")
	clean += if bad == 0 then 1 else 0
end

local kept = 0
for m in others do
	kept += if m.Parent == kit then 1 else 0
end
if clean == 2 then
	src:Destroy()
else
	say("the import is kept in ServerStorage so you can look at it")
end
say("ShopkeepersKit2: %d of 2 keepers clean, %d other models in ShopkeepersKit untouched", clean, kept)
local text = table.concat(report, "\\n")
print(text)
return text
'''


def export(built):
    bpy.ops.object.select_all(action="DESELECT")
    for _, root, objs in built:
        for o in (root, *objs):
            o.select_set(True)
    path = os.path.join(ROOT, "models", "ShopkeepersKit2.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=True, use_selection=True, export_animations=False)
    print("EXPORTED", os.path.getsize(path), "bytes")
    manifest, lines, table = {"version": 1, "facing": "+Z once uploaded (the glb itself looks to -Z)", "models": {}}, [], []
    for ch, _, objs in built:
        lo, hi = measure(objs)
        size = [round(h - l, 3) for l, h in zip(lo, hi)]
        parts, items = {}, []
        for o in sorted(objs, key=lambda o: o.name):
            c = ch.colors[o.name.split("_")[1]]
            mat = c[3] if len(c) > 3 else "SmoothPlastic"
            pl, ph = measure([o])
            ps = [round(h - l, 3) for l, h in zip(pl, ph)]
            mid = [round((h + l) / 2, 3) for l, h in zip(pl, ph)]
            place = [-mid[0] + 0.0, mid[1], -mid[2] + 0.0]  # turned half round: facing +Z
            parts[o.name] = {"size": ps, "centre": place, "color": list(c[:3]), "material": mat, "tris": sum(len(p.vertices) - 2 for p in o.data.polygons)}
            items.append("%s=%d,%d,%d,%s,%s" % (o.name, *c[:3], mat, ",".join("%.3f" % x for x in ps + place)))
            table.append('\t\t["%s"] = Color3.fromRGB(%d, %d, %d),' % (o.name, *c[:3]))
        manifest["models"][ch.name] = {"title": ch.title, "size": size, "tris": sum(p["tris"] for p in parts.values()), "parts": parts}
        lines.append("%s|%s|%s" % (ch.name, " x ".join("%.2f" % s for s in size), ";".join(items)))
    write(os.path.join(ROOT, "models", "ShopkeepersKit2_manifest.json"), json.dumps(manifest, indent=1) + "\n")
    write(os.path.join(ROOT, "models", "ShopkeepersKit2_import.luau"), IMPORT.replace("@@LINES@@", "\n".join(lines)))
    print("\n".join(sorted(table)))


# ------------------------------------------------------------------------------------------------ pictures
def plain(name, size, centre, rgb):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    for vert in bmesh.ops.create_cube(bm, size=1.0)["verts"]:
        vert.co = v(vert.co.x * size[0] + centre[0], vert.co.y * size[1] + centre[1], vert.co.z * size[2] + centre[2])
    bm.to_mesh(me)
    bm.free()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*((x / 255) ** 2.2 for x in rgb), 1)
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def setup_scene():
    sc = bpy.context.scene
    try:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    except Exception:
        sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    # a calmer sky light than in the first sheet: that one turned every white blue
    bg.inputs["Color"].default_value = (0.5, 0.66, 0.82, 1)
    bg.inputs["Strength"].default_value = 0.62
    sc.world = world
    for rot, e, col in (((50, 0, 142), 2.6, (1.0, 0.95, 0.87)), ((60, 0, -140), 0.5, (0.9, 0.95, 1.0))):
        s = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        s.data.energy, s.data.color = e, col
        s.rotation_euler = tuple(DEG(a) for a in rot)
        sc.collection.objects.link(s)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def shot(sc, cam, pos, look, lens, w, h, path):
    cam.location = v(*pos)
    cam.data.lens = lens
    cam.rotation_euler = (v(*look) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    built = []
    for ch in (smoothie_keeper(), market_keeper()):
        for line in ch.flicker():
            print("FLICKER", ch.name, line)
        root, objs = ch.build()
        built.append((ch, root, objs))
        lo, hi = measure(objs)
        size = [h - l for l, h in zip(lo, hi)]
        tris = sum(len(p.vertices) - 2 for o in objs for p in o.data.polygons)
        print(ch.name, "size", [round(s, 2) for s in size], "x/z", [round(a, 2) for a in (lo[0], hi[0], lo[2], hi[2])], "bottom", round(lo[1], 3),
              "tris", tris, "parts", len(objs), "" if tris <= MAX_TRIS and len(objs) <= MAX_PARTS and abs(lo[1]) < 0.002 and all(s <= m for s, m in zip(size, MAX_SIZE)) else "OVER THE LIMIT")
    if not QUICK:
        export(built)
    sc, cam = setup_scene()
    prev = os.path.join(ROOT, "previews")
    tmp = os.environ.get("KEEPERS2_TMP")
    ground = plain("Ground", (90, 0.2, 90), (0, -0.1, 0), (233, 214, 170))
    built[0][1].location, built[1][1].location = v(2.9, 0, 0), v(-2.9, 0, 0)
    shot(sc, cam, (8, 7, -17.5), (0, 3.75, 0), 44, 1400, 900, os.path.join(prev, "Shopkeepers2_Sheet.png"))
    if tmp:
        shot(sc, cam, (0, 4.6, -20), (0, 3.7, 0), 46, 1400, 900, os.path.join(tmp, "front.png"))
        shot(sc, cam, (-9, 6, -17), (0, 3.7, 0), 44, 1400, 900, os.path.join(tmp, "other.png"))
        shot(sc, cam, (6, 8, 18), (0, 3.7, 0), 44, 1400, 900, os.path.join(tmp, "back.png"))
    shop = [plain("Counter", (12.4, 3.1, 1.2), (0, 1.55, -2.7), (150, 104, 66)), plain("CounterTop", (12.9, 0.3, 1.7), (0, 3.25, -2.7), (196, 146, 96)),
            plain("Wall", (15, 10, 0.3), (0, 5, 4), (120, 176, 184))]
    shot(sc, cam, (-1.5, 6.0, -15), (0, 4.9, 0), 44, 1400, 800, os.path.join(prev, "Shopkeepers2_Counter.png"))
    for o in (ground, *shop):
        bpy.data.objects.remove(o, do_unlink=True)
    if not QUICK:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "Shopkeepers2.blend"))
    print("DONE")


main()
