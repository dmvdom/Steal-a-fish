# Shopkeepers for every shop in Steal a Fish (our own characters, blocky voxel style, strong silhouettes).
# Units = studs, Roblox axes (front = -Z), each built round its own origin with its feet at y = 0.
# One mesh object per material group per character (named <Char>_<Group>), so Roblox gets one MeshPart each.
#
#   Fisherman  Old Barnacle    - Tackle & Trinkets stall (Swimming Gear + Decorations)  : salty sea captain,
#                                rain slicker + sou'wester, huge beard, pipe, harpoon, fish on his belt
#   GemKeeper  Old Salt        - Seashell Shop (GemHut)  : the first fisherman design, rain hat + fishing rod
#   DecorKeeper Marina         - Decor Shop (DecorHut)   : a painter woman, coral hair bun + starfish clip, brush + palette
#   (shell_keeper, the hermit crab, is kept in the file but not built)
#   VipKeeper  Sir Blubberton  - VIP Cabana / Lagoon Store : a walrus in a tux, monocle, gold chain, top hat
#   BoatKeeper Rivet           - Boat Workshop (every base) : a penguin mechanic, goggles, overalls, giant wrench
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --factory-startup \
#       --python make_shopkeepers.py -- "<assets folder>"
#
# Writes assets/models/ShopkeepersKit.glb, assets/previews/Fisherman_Front.png, Fisherman_ThreeQuarter.png,
# Shopkeepers_Sheet.png and assets/blender/Shopkeepers.blend. Nothing is uploaded by this script.
import bpy, bmesh, math, os, sys
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
R2B = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # Roblox (x, y, z) -> Blender
DEG = math.radians


def v(x, y, z):
    return R2B @ Vector((x, y, z))


class Char:
    """one character: groups of boxes, each group one colour"""

    def __init__(self, name, colors):
        self.name, self.colors, self.bms = name, colors, {}

    def box(self, g, size, centre, yaw=0.0, tilt=0.0, roll=0.0):
        bm = self.bms.setdefault(g, bmesh.new())
        rot = Matrix.Rotation(yaw, 3, "Y") @ Matrix.Rotation(tilt, 3, "X") @ Matrix.Rotation(roll, 3, "Z")
        for vert in bmesh.ops.create_cube(bm, size=1.0)["verts"]:
            p = rot @ Vector((vert.co.x * size[0], vert.co.y * size[1], vert.co.z * size[2])) + Vector(centre)
            vert.co = v(*p)

    def build(self):
        root = bpy.data.objects.new(self.name, None)
        bpy.context.scene.collection.objects.link(root)
        objs = []
        for g, bm in self.bms.items():
            me = bpy.data.meshes.new(f"{self.name}_{g}")
            bm.normal_update()
            bm.to_mesh(me)
            bm.free()
            c = self.colors[g]
            lin = tuple((x / 255) ** 2.2 for x in c[:3])
            mat = bpy.data.materials.new(f"M_{self.name}_{g}")
            mat.diffuse_color = (*lin, 1)
            mat.use_nodes = True
            bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            bsdf.inputs["Base Color"].default_value = (*lin, 1)
            metal = len(c) > 3 and c[3] == "metal"
            glow = len(c) > 3 and c[3] == "glow"
            bsdf.inputs["Roughness"].default_value = 0.3 if metal else 0.7
            bsdf.inputs["Metallic"].default_value = 0.85 if metal else 0.0
            if glow:
                bsdf.inputs["Emission Color"].default_value = (*lin, 1)
                bsdf.inputs["Emission Strength"].default_value = 2.0
            me.materials.append(mat)
            o = bpy.data.objects.new(f"{self.name}_{g}", me)
            bpy.context.scene.collection.objects.link(o)
            o.parent = root
            objs.append(o)
        return root, objs


def fish(c, g, fin, x, y, z, s=1.0, hang=True):
    """a blocky fish hanging nose-down (hang) or lying flat"""
    if hang:
        c.box(g, (0.5 * s, 1.3 * s, 0.35 * s), (x, y, z))
        c.box(fin, (0.7 * s, 0.35 * s, 0.25 * s), (x, y + 0.8 * s, z))
        c.box("Eyes", (0.12, 0.12, 0.05), (x + 0.12 * s, y - 0.35 * s, z - 0.19 * s))
    else:
        c.box(g, (1.3 * s, 0.5 * s, 0.35 * s), (x, y, z))
        c.box(fin, (0.35 * s, 0.7 * s, 0.25 * s), (x + 0.8 * s, y, z))


# ------------------------------------------------------------------------------------------------ captain
def fisherman():
    c = Char("Fisherman", {
        "Slicker": (255, 196, 30), "SlickerDark": (225, 150, 20), "Trousers": (45, 60, 95), "Boots": (40, 42, 50),
        "BootCuff": (120, 80, 50), "Skin": (215, 150, 110), "Beard": (240, 240, 235), "Eyes": (25, 25, 35),
        "Nose": (220, 95, 80), "Belt": (95, 60, 35), "Brass": (240, 180, 60, "metal"), "Pipe": (110, 65, 35),
        "Smoke": (235, 240, 245), "Shaft": (130, 85, 50), "Steel": (200, 210, 220, "metal"), "Rope": (225, 200, 150),
        "Catch": (255, 130, 60), "CatchFin": (255, 200, 80), "Patch": (30, 30, 35),
    })
    # heavy boots with turned-down leather cuffs
    for sx in (-1, 1):
        c.box("Boots", (1.0, 1.4, 1.5), (sx * 0.55, 0.7, -0.15))
        c.box("Boots", (1.0, 0.35, 0.5), (sx * 0.55, 0.18, -0.95))
        c.box("BootCuff", (1.15, 0.4, 1.15), (sx * 0.55, 1.5, 0))
        c.box("Trousers", (0.85, 0.9, 0.85), (sx * 0.55, 2.1, 0))
    # long slicker, flared at the hem, buttoned with brass toggles, collar turned up
    c.box("Slicker", (2.9, 0.9, 1.8), (0, 2.75, 0))
    c.box("Slicker", (2.6, 1.4, 1.6), (0, 3.85, 0))
    c.box("Slicker", (2.5, 1.2, 1.5), (0, 5.0, 0))
    c.box("SlickerDark", (0.12, 3.4, 0.06), (0, 3.9, -0.82))  # front seam
    for y in (3.3, 4.1, 4.9):
        c.box("Brass", (0.3, 0.16, 0.1), (0.22, y, -0.86))
    c.box("SlickerDark", (2.7, 0.7, 1.7), (0, 5.75, 0.05))  # turned-up collar
    # belt with a big brass buckle, a fish hung on his hip, a coil of rope on the other
    c.box("Belt", (2.75, 0.4, 1.7), (0, 3.4, 0))
    c.box("Brass", (0.6, 0.5, 0.12), (0, 3.4, -0.88))
    c.box("Belt", (0.6, 0.12, 0.1), (0, 3.4, -0.95))
    c.box("Rope", (0.1, 0.6, 0.1), (1.3, 3.0, -0.5))
    fish(c, "Catch", "CatchFin", 1.35, 2.0, -0.5, 0.9)
    for k in range(3):
        c.box("Rope", (0.9 - k * 0.15, 0.18, 0.9 - k * 0.15), (-1.55, 3.1 + k * 0.17, 0.25), roll=DEG(90))
    # arms: left hand up at his pipe, right fist on the harpoon
    c.box("Slicker", (0.85, 1.9, 0.85), (-1.65, 4.75, -0.2), roll=DEG(-15))
    c.box("Slicker", (0.8, 1.3, 0.8), (-1.25, 5.45, -0.85), tilt=DEG(70))
    c.box("Skin", (0.6, 0.6, 0.6), (-0.95, 5.75, -1.35))
    c.box("Slicker", (0.85, 1.9, 0.85), (1.7, 4.6, -0.3), roll=DEG(15))
    c.box("Slicker", (0.8, 1.0, 0.8), (2.0, 4.0, -0.75), tilt=DEG(40))
    c.box("Skin", (0.65, 0.65, 0.65), (2.15, 3.95, -1.25))
    # harpoon: taller than him, brass collar, barbed steel head, rope tail
    c.box("Shaft", (0.22, 10.0, 0.22), (2.15, 5.0, -1.25))
    c.box("Brass", (0.4, 0.5, 0.4), (2.15, 9.6, -1.25))
    c.box("Steel", (0.3, 1.3, 0.14), (2.15, 10.5, -1.25))
    c.box("Steel", (0.75, 0.75, 0.12), (2.15, 11.3, -1.25), roll=DEG(45))
    for sx in (-1, 1):
        c.box("Steel", (0.14, 0.7, 0.12), (2.15 + sx * 0.32, 10.25, -1.25), roll=DEG(sx * -30))
    c.box("Rope", (0.08, 1.4, 0.08), (2.35, 8.9, -1.25), roll=DEG(-10))
    # head: weathered face, eye patch, bulbous nose, huge beard down to his chest
    c.box("Skin", (1.9, 1.8, 1.7), (0, 6.75, 0))
    c.box("Beard", (2.1, 1.3, 0.7), (0, 6.0, -0.65))
    c.box("Beard", (1.7, 1.0, 0.6), (0, 5.2, -0.75))
    c.box("Beard", (1.0, 0.6, 0.5), (0, 4.55, -0.8))
    c.box("Beard", (1.6, 0.35, 0.35), (0, 6.65, -0.95))  # moustache
    for sx in (-1, 1):
        c.box("Beard", (0.35, 1.3, 1.3), (sx * 1.0, 6.5, 0.15))  # mutton chops
        c.box("Beard", (0.7, 0.28, 0.25), (sx * 0.5, 7.45, -0.88), roll=DEG(sx * -12))  # bushy brows
    c.box("Eyes", (0.26, 0.32, 0.08), (0.45, 7.1, -0.88))  # good eye
    c.box("Patch", (0.5, 0.45, 0.08), (-0.45, 7.1, -0.89))
    c.box("Patch", (1.95, 0.08, 0.06), (0, 7.3, -0.87), roll=DEG(-14))  # patch strap
    c.box("Nose", (0.45, 0.45, 0.35), (0, 6.85, -0.98))
    c.box("Brass", (0.15, 0.3, 0.15), (1.0, 6.4, -0.25))  # gold earring
    # pipe from the corner of his mouth, curl of smoke
    c.box("Pipe", (0.7, 0.15, 0.15), (-0.75, 6.3, -1.0))
    c.box("Pipe", (0.35, 0.5, 0.35), (-1.2, 6.5, -1.05))
    for k, (dx, dy, s) in enumerate(((0, 1.2, 0.35), (0.25, 1.65, 0.28), (0.05, 2.05, 0.22))):
        c.box("Smoke", (s, s, s), (-1.5 - dx, 6.9 + dy, -1.05))
    # sou'wester: crown + wide brim, long flap down the back
    c.box("Slicker", (2.1, 0.9, 1.9), (0, 8.05, 0.05))
    c.box("Slicker", (1.7, 0.3, 1.5), (0, 8.6, 0.05))
    c.box("SlickerDark", (3.0, 0.22, 2.8), (0, 7.6, 0.1), tilt=DEG(-6))
    c.box("SlickerDark", (2.4, 0.18, 1.0), (0, 7.3, 1.45), tilt=DEG(25))
    return c


# ------------------------------------------------------------------------------------------------ others
def shell_keeper():
    c = Char("ShellKeeper", {
        "Conch": (255, 170, 185), "ConchInner": (255, 225, 200), "ConchStripe": (230, 120, 150), "Crab": (235, 90, 60),
        "CrabDark": (190, 60, 45), "Eyes": (25, 25, 35), "EyeWhite": (250, 250, 250), "Pearl": (250, 245, 235),
        "Gold": (255, 200, 60, "metal"), "Shawl": (120, 70, 200), "Gem": (80, 230, 255, "glow"),
    })
    # the big conch she lives in, spiral rings rising behind her
    for k in range(5):
        s = 3.6 - k * 0.6
        c.box("Conch" if k % 2 == 0 else "ConchStripe", (s, 1.1, s), (0, 0.6 + k * 1.0, 0.6 + k * 0.15), yaw=DEG(k * 12))
    c.box("Conch", (0.6, 1.2, 0.6), (0, 5.6, 1.3))
    c.box("ConchInner", (2.6, 2.4, 0.3), (0, 1.9, -1.15))  # the opening
    # crab body peeking out, big eye stalks, one huge claw holding a pearl
    c.box("Crab", (2.2, 1.3, 1.2), (0, 2.6, -1.2))
    for sx in (-1, 1):
        c.box("Crab", (0.25, 1.4, 0.25), (sx * 0.5, 3.9, -1.3))
        c.box("EyeWhite", (0.55, 0.55, 0.55), (sx * 0.5, 4.75, -1.3))
        c.box("Eyes", (0.25, 0.3, 0.1), (sx * 0.5, 4.75, -1.6))
        for k in range(3):
            c.box("CrabDark", (0.25, 1.0, 0.25), (sx * (0.9 + k * 0.3), 1.0, -1.4 - k * 0.2), roll=DEG(sx * 35))
    c.box("Crab", (0.6, 0.6, 1.2), (1.5, 2.9, -1.6))
    c.box("Crab", (1.4, 1.1, 1.2), (2.0, 3.6, -2.0))
    c.box("CrabDark", (1.2, 0.5, 0.6), (2.0, 4.35, -2.4), tilt=DEG(-20))
    c.box("Pearl", (0.7, 0.7, 0.7), (2.0, 4.8, -2.6))
    c.box("Crab", (0.5, 0.5, 0.9), (-1.4, 2.6, -1.6))
    c.box("CrabDark", (0.8, 0.7, 0.7), (-1.7, 2.7, -2.0))
    # fortune-teller shawl, gold hoops, a glowing gem on the shell
    c.box("Shawl", (2.4, 0.4, 1.4), (0, 3.25, -1.2))
    c.box("Gold", (0.18, 0.4, 0.18), (-0.85, 3.3, -1.95))
    c.box("Gem", (0.7, 0.7, 0.4), (0, 4.4, 0.2), roll=DEG(45))
    return c


def gem_keeper():
    """the first fisherman design (Fisherman_Preview.png), now the Seashell Shop keeper"""
    c = Char("GemKeeper", {
        "Coat": (255, 205, 50), "Overalls": (60, 95, 160), "Boots": (55, 60, 70), "Skin": (240, 190, 150),
        "Beard": (235, 235, 230), "Hat": (255, 205, 50), "Eyes": (25, 25, 35), "Rod": (120, 80, 50),
        "Line": (225, 200, 150), "Catch": (255, 150, 60),
    })
    for sx in (-1, 1):
        c.box("Boots", (0.9, 1.1, 1.2), (sx * 0.5, 0.55, -0.1))
        c.box("Overalls", (0.8, 1.6, 0.8), (sx * 0.5, 1.9, 0))
    c.box("Coat", (2.2, 2.4, 1.3), (0, 3.9, 0))
    c.box("Coat", (2.4, 0.5, 1.4), (0, 2.85, 0))
    c.box("Overalls", (1.2, 1.3, 0.1), (0, 3.5, -0.68))
    for sx in (-1, 1):
        c.box("Overalls", (0.22, 1.2, 0.1), (sx * 0.5, 4.5, -0.68))
        c.box("Line", (0.18, 0.18, 0.12), (sx * 0.5, 4.0, -0.74))
    c.box("Coat", (0.7, 2.0, 0.7), (-1.45, 3.9, -0.3), tilt=DEG(30))
    c.box("Skin", (0.55, 0.55, 0.55), (-1.45, 2.95, -0.85))
    c.box("Coat", (0.7, 2.0, 0.7), (1.45, 4.2, -0.3), tilt=DEG(-35))
    c.box("Skin", (0.55, 0.55, 0.55), (1.45, 4.95, -0.95))
    c.box("Rod", (0.15, 7.0, 0.15), (1.45, 7.0, -0.2), tilt=DEG(-8))
    c.box("Line", (0.04, 2.0, 0.04), (1.45, 9.4, -1.4))
    c.box("Catch", (0.4, 0.6, 0.25), (1.45, 8.3, -1.4))
    c.box("Skin", (1.7, 1.7, 1.5), (0, 5.95, 0))
    c.box("Beard", (1.8, 1.0, 0.5), (0, 5.4, -0.7))
    c.box("Beard", (1.2, 0.5, 0.45), (0, 4.8, -0.65))
    c.box("Beard", (1.3, 0.28, 0.3), (0, 5.95, -0.85))
    for sx in (-1, 1):
        c.box("Beard", (0.5, 0.25, 0.2), (sx * 0.55, 6.55, -0.8))
        c.box("Eyes", (0.22, 0.3, 0.1), (sx * 0.4, 6.3, -0.78))
        c.box("Beard", (0.25, 0.6, 1.0), (sx * 0.9, 5.8, 0.1))
    c.box("Catch", (0.35, 0.3, 0.25), (0, 6.15, -0.85))
    c.box("Hat", (1.9, 0.8, 1.7), (0, 7.1, 0.05))
    c.box("Hat", (2.6, 0.2, 2.4), (0, 6.75, 0.2))
    c.box("Hat", (2.2, 0.15, 0.8), (0, 6.6, 1.3), tilt=DEG(15))
    return c


def decor_keeper():
    """Marina, the Decor Shop painter: coral-pink hair in a bun with a starfish clip, sea-green dress, paint apron"""
    c = Char("DecorKeeper", {
        "Skin": (225, 170, 130), "Hair": (255, 110, 130), "HairDark": (215, 75, 105), "Dress": (70, 190, 170),
        "Apron": (250, 244, 232), "Eyes": (25, 25, 35), "Lips": (210, 70, 90), "Cheek": (250, 140, 140),
        "Star": (255, 190, 60), "Shell": (250, 230, 240), "Sandal": (150, 100, 60), "Wood": (170, 120, 75),
        "Paint1": (255, 120, 90), "Paint2": (90, 200, 255), "Paint3": (255, 215, 70),
    })
    for sx in (-1, 1):
        c.box("Sandal", (0.75, 0.25, 1.1), (sx * 0.45, 0.13, -0.15))
        c.box("Skin", (0.6, 1.3, 0.6), (sx * 0.45, 0.9, 0))
    # flared dress, apron with paint splats, a belt bow
    c.box("Dress", (2.6, 1.1, 1.7), (0, 1.95, 0))
    c.box("Dress", (2.2, 1.0, 1.4), (0, 3.0, 0))
    c.box("Dress", (1.9, 1.3, 1.2), (0, 4.1, 0))
    c.box("Apron", (1.7, 2.6, 0.1), (0, 2.7, -0.86))
    c.box("Apron", (1.1, 0.9, 0.1), (0, 4.2, -0.62))
    c.box("Paint1", (0.45, 0.35, 0.05), (-0.4, 2.2, -0.92))
    c.box("Paint2", (0.35, 0.3, 0.05), (0.45, 3.0, -0.92))
    c.box("Paint3", (0.3, 0.3, 0.05), (0.1, 1.7, -0.92))
    # arms: palette on the left, brush raised in the right
    c.box("Skin", (0.55, 1.8, 0.55), (-1.25, 3.7, -0.3), roll=DEG(-15))
    c.box("Wood", (1.8, 0.15, 1.3), (-1.7, 2.9, -0.8), yaw=DEG(20))
    for k, g in enumerate(("Paint1", "Paint2", "Paint3")):
        c.box(g, (0.3, 0.12, 0.3), (-2.1 + k * 0.45, 3.02, -1.0))
    c.box("Skin", (0.55, 1.8, 0.55), (1.3, 4.3, -0.5), roll=DEG(30), tilt=DEG(30))
    c.box("Wood", (0.16, 2.6, 0.16), (1.85, 5.5, -1.0), roll=DEG(-15))
    c.box("Paint1", (0.3, 0.5, 0.3), (2.2, 6.8, -1.0), roll=DEG(-15))
    # head: eyes with lashes, rosy cheeks, smile, shell earrings
    c.box("Skin", (1.7, 1.7, 1.5), (0, 5.65, 0))
    for sx in (-1, 1):
        c.box("Eyes", (0.25, 0.35, 0.08), (sx * 0.4, 5.85, -0.78))
        c.box("Eyes", (0.12, 0.08, 0.06), (sx * 0.58, 6.08, -0.79))
        c.box("Cheek", (0.3, 0.18, 0.05), (sx * 0.55, 5.45, -0.77))
        c.box("Shell", (0.25, 0.3, 0.15), (sx * 0.9, 5.2, -0.1))
    c.box("Lips", (0.45, 0.14, 0.06), (0, 5.2, -0.77))
    # long coral hair: fringe, sides, down the back, a big bun with a starfish clip
    c.box("Hair", (1.9, 0.5, 1.7), (0, 6.6, 0.05))
    c.box("Hair", (1.8, 0.35, 0.25), (0.2, 6.35, -0.78), roll=DEG(-8))
    for sx in (-1, 1):
        c.box("Hair", (0.3, 1.9, 1.4), (sx * 0.95, 5.5, 0.15))
    c.box("HairDark", (1.9, 2.8, 0.4), (0, 4.9, 0.85))
    c.box("Hair", (1.1, 1.0, 1.0), (0, 7.2, 0.4))
    c.box("Star", (0.7, 0.2, 0.12), (0.5, 7.3, -0.15))
    c.box("Star", (0.2, 0.7, 0.12), (0.5, 7.3, -0.15))
    return c


def vip_keeper():
    c = Char("VipKeeper", {
        "Hide": (150, 105, 90), "HideLight": (190, 150, 130), "Tux": (30, 30, 45), "Shirt": (250, 250, 250),
        "Bow": (200, 30, 60), "Tusk": (250, 245, 225), "Gold": (255, 200, 60, "metal"), "Eyes": (25, 25, 35),
        "Hat": (25, 25, 35), "Whisker": (110, 75, 60), "Lens": (200, 240, 255, "glow"),
    })
    # big round walrus body in a tuxedo with tails, flippers for feet
    for sx in (-1, 1):
        c.box("Hide", (1.2, 0.4, 1.6), (sx * 0.8, 0.2, -0.3))
    c.box("Tux", (3.4, 2.4, 2.4), (0, 1.6, 0))
    c.box("Tux", (3.2, 2.0, 2.3), (0, 3.6, 0))
    c.box("Tux", (1.8, 1.4, 0.3), (0, 1.0, 1.3), tilt=DEG(-10))  # coat tails
    c.box("Shirt", (1.2, 3.0, 0.1), (0, 3.0, -1.2))
    for y in (2.2, 2.8, 3.4):
        c.box("Gold", (0.2, 0.2, 0.1), (0, y, -1.27))
    c.box("Bow", (1.0, 0.45, 0.2), (0, 4.5, -1.25))
    # gold chain and pocket watch, flippers: one holds a velvet rope post
    c.box("Gold", (0.1, 0.1, 0.1), (0.9, 2.6, -1.22))
    for k in range(5):
        c.box("Gold", (0.18, 0.1, 0.06), (0.3 + k * 0.14, 2.75 - abs(k - 2) * 0.1, -1.24))
    c.box("Tux", (0.9, 2.0, 0.9), (-1.9, 3.2, -0.2), roll=DEG(-25))
    c.box("Hide", (0.8, 0.5, 1.2), (-2.3, 2.1, -0.5))
    c.box("Tux", (0.9, 2.0, 0.9), (1.9, 3.4, -0.5), roll=DEG(25), tilt=DEG(25))
    c.box("Hide", (0.8, 0.5, 1.2), (2.3, 2.5, -1.2))
    c.box("Gold", (0.25, 3.2, 0.25), (2.4, 1.6, -1.4))
    c.box("Gold", (0.6, 0.5, 0.6), (2.4, 3.3, -1.4))
    # head: whiskered muzzle, long tusks, monocle, little top hat
    c.box("Hide", (2.6, 2.0, 2.2), (0, 5.6, 0))
    c.box("HideLight", (2.2, 1.0, 0.7), (0, 5.0, -1.1))
    for sx in (-1, 1):
        c.box("Tusk", (0.3, 1.6, 0.3), (sx * 0.55, 3.9, -1.25))
        c.box("Eyes", (0.3, 0.35, 0.08), (sx * 0.6, 6.1, -1.12))
        for k in range(3):
            c.box("Whisker", (0.08, 0.08, 0.08), (sx * (0.3 + k * 0.3), 5.0, -1.48))
    c.box("Gold", (0.8, 0.8, 0.08), (0.6, 6.1, -1.16))
    c.box("Lens", (0.55, 0.55, 0.05), (0.6, 6.1, -1.2))
    c.box("Gold", (0.05, 1.4, 0.05), (1.0, 5.4, -1.15))
    c.box("Hat", (2.0, 0.2, 2.0), (0, 6.7, 0))
    c.box("Hat", (1.4, 1.5, 1.4), (0, 7.5, 0))
    c.box("Bow", (1.45, 0.3, 1.45), (0, 6.95, 0))
    return c


def blob(c, g, cy, cz, rx, ry, rz, y0, y1, step=0.4, sx=1.0, front_only=False):
    """a voxel ellipsoid: stacked slices, each two crossed boxes so the corners step in"""
    y = y0 + step / 2
    while y < y1:
        t = (y - cy) / ry
        if abs(t) < 1:
            k = math.sqrt(1 - t * t)
            w, d = 2 * rx * k * sx, 2 * rz * k
            if front_only:
                c.box(g, (w * 0.8, step, 0.25), (0, y, cz - d / 2 - 0.02))
                c.box(g, (w * 0.55, step, 0.12), (0, y, cz - d / 2 - 0.15))
            else:
                c.box(g, (w, step, d * 0.72), (0, y, cz))
                c.box(g, (w * 0.74, step, d), (0, y, cz))
        y += step


def boat_keeper():
    c = Char("BoatKeeper", {
        "Feather": (30, 34, 48), "Belly": (245, 245, 240), "Beak": (255, 140, 20), "Feet": (255, 125, 20),
        "Overalls": (55, 125, 205), "Grease": (60, 60, 60), "Strap": (95, 62, 38), "Lens": (120, 230, 255, "glow"),
        "Steel": (190, 200, 210, "metal"), "Eyes": (20, 20, 30), "Rag": (230, 70, 60), "Brass": (240, 180, 60, "metal"),
        "Belt": (120, 75, 40), "Handle": (220, 60, 50), "Cheek": (255, 150, 170),
    })
    # webbed orange feet, three toes each
    for sx in (-1, 1):
        c.box("Feet", (0.95, 0.3, 0.8), (sx * 0.6, 0.15, -0.55))
        for tx in (-0.32, 0, 0.32):
            c.box("Feet", (0.26, 0.26, 0.45), (sx * 0.6 + tx, 0.13, -1.05))
    # round egg-shaped body, white belly on the front
    blob(c, "Feather", 2.7, 0.1, 1.55, 2.4, 1.3, 0.3, 5.0)
    blob(c, "Belly", 2.7, 0.1, 1.2, 2.2, 1.3, 2.8, 4.7, front_only=True)
    # blue overalls round the bottom half, bib + straps over the belly, rag in the pocket
    blob(c, "Overalls", 2.7, 0.0, 1.6, 2.4, 1.6, 0.3, 2.5, sx=1.03)
    c.box("Overalls", (1.5, 1.3, 0.18), (0, 3.25, -1.6))
    c.box("Overalls", (0.6, 0.45, 0.06), (0, 3.35, -1.72))  # bib pocket
    for sx in (-1, 1):
        c.box("Overalls", (0.25, 1.6, 0.14), (sx * 0.6, 4.2, -1.4), tilt=DEG(-18))
        c.box("Brass", (0.22, 0.22, 0.1), (sx * 0.6, 3.75, -1.72))
    c.box("Rag", (0.4, 0.8, 0.1), (0.95, 1.4, -1.6), roll=DEG(10))
    c.box("Grease", (0.45, 0.25, 0.05), (-0.45, 3.9, -1.32))
    # tool belt: band, buckle, hammer, screwdriver, pouch
    blob(c, "Belt", 2.7, 0.0, 1.66, 2.4, 1.65, 2.35, 2.75, sx=1.03)
    c.box("Brass", (0.55, 0.45, 0.1), (0, 2.55, -1.78))
    c.box("Belt", (0.6, 0.7, 0.4), (-1.15, 2.1, -0.9), yaw=DEG(35))  # pouch
    c.box("Steel", (0.12, 0.5, 0.12), (-1.15, 2.7, -0.95), yaw=DEG(35))
    c.box("Handle", (0.18, 0.8, 0.18), (1.35, 2.1, -0.7))  # hammer
    c.box("Steel", (0.6, 0.25, 0.25), (1.35, 2.55, -0.7))
    c.box("Handle", (0.2, 0.5, 0.2), (0.6, 2.2, -1.78))  # screwdriver
    c.box("Steel", (0.08, 0.45, 0.08), (0.6, 1.75, -1.78))
    # flippers: one on the hip, one holding a wrench as big as he is over his shoulder
    c.box("Feather", (0.45, 2.0, 1.0), (-1.75, 2.9, 0.1), roll=DEG(-18))
    c.box("Feather", (0.35, 0.6, 0.7), (-1.95, 1.85, 0.1), roll=DEG(-18))
    c.box("Feather", (0.45, 2.0, 1.0), (1.6, 4.2, -0.2), roll=DEG(140))
    c.box("Steel", (0.4, 4.2, 0.3), (1.9, 4.6, 0.4), roll=DEG(30))
    c.box("Steel", (1.4, 0.9, 0.3), (2.95, 6.4, 0.4), roll=DEG(30))
    c.box("Feather", (0.6, 0.6, 0.35), (3.15, 6.6, 0.4), roll=DEG(30))  # the wrench's jaw gap
    # round head: white face, orange beak, eyes, goggles pushed up on the forehead
    blob(c, "Feather", 5.5, 0.1, 1.2, 1.15, 1.15, 4.5, 6.65, step=0.3)
    blob(c, "Belly", 5.3, -0.05, 0.85, 0.65, 1.05, 4.7, 5.9, step=0.3, front_only=True)
    c.box("Beak", (0.7, 0.35, 0.7), (0, 5.3, -1.35))
    c.box("Beak", (0.45, 0.22, 0.45), (0, 5.2, -1.8))
    for sx in (-1, 1):
        c.box("Eyes", (0.25, 0.35, 0.08), (sx * 0.45, 5.7, -1.18))
        c.box("Belly", (0.09, 0.09, 0.04), (sx * 0.42, 5.8, -1.23))
        c.box("Cheek", (0.25, 0.15, 0.05), (sx * 0.72, 5.3, -1.05))
        c.box("Steel", (0.7, 0.7, 0.3), (sx * 0.42, 6.25, -1.0))
        c.box("Lens", (0.48, 0.48, 0.1), (sx * 0.42, 6.25, -1.17))
    c.box("Strap", (2.45, 0.3, 2.25), (0, 6.25, 0.1))
    c.box("Feather", (0.25, 0.55, 0.25), (0.15, 6.85, 0.25), roll=DEG(-25))  # tuft
    return c


# ------------------------------------------------------------------------------------------------ render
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
    bg.inputs["Color"].default_value = (0.35, 0.6, 0.85, 1)
    bg.inputs["Strength"].default_value = 0.8
    sc.world = world
    for rot, e, col in (((50, 0, -30), 3.2, (1.0, 0.92, 0.8)), ((60, 0, 150), 1.2, (0.6, 0.8, 1.0))):
        s = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        s.data.energy, s.data.color = e, col
        s.rotation_euler = tuple(DEG(a) for a in rot)
        sc.collection.objects.link(s)
    # sand ground
    me = bpy.data.meshes.new("Ground")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        vert.co = v(vert.co.x * 80, vert.co.y * 0.2 - 0.1, vert.co.z * 80)
    bm.to_mesh(me)
    bm.free()
    m = bpy.data.materials.new("Sand")
    m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.85, 0.7, 0.45, 1)
    me.materials.append(m)
    g = bpy.data.objects.new("Ground", me)
    sc.collection.objects.link(g)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam, g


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
    chars = [fisherman(), gem_keeper(), decor_keeper(), vip_keeper(), boat_keeper()]
    built = [ch.build() for ch in chars]
    # export: every character at the origin (pivot = feet centre)
    os.makedirs(os.path.join(ROOT, "models"), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for root, objs in built:
        root.select_set(True)
        for o in objs:
            o.select_set(True)
    path = os.path.join(ROOT, "models", "ShopkeepersKit.glb")
    kw = dict(filepath=path, export_format="GLB", export_yup=True, export_apply=True, use_selection=True)
    try:
        bpy.ops.export_scene.gltf(export_animations=False, **kw)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
    print("EXPORTED", path)

    sc, cam, ground = setup_scene()
    prev = os.path.join(ROOT, "previews")
    roots = [r for r, _ in built]
    # fisherman alone: front and 3/4
    for r in roots[1:]:
        r.hide_render = True
        for ch in r.children:
            ch.hide_render = True
    shot(sc, cam, (0, 6, -17), (0, 5.4, 0), 50, 900, 1100, os.path.join(prev, "Fisherman_Front.png"))
    shot(sc, cam, (-11, 8, -12), (0.4, 5.4, 0), 50, 900, 1100, os.path.join(prev, "Fisherman_ThreeQuarter.png"))
    # everyone in a row, 3/4 from the front
    for i, r in enumerate(roots):
        r.location = v((i - 2) * 6.5, 0, 0)
        r.hide_render = False
        for ch in r.children:
            ch.hide_render = False
    shot(sc, cam, (-10, 11, -36), (0, 4.6, 0), 34, 2000, 900, os.path.join(prev, "Shopkeepers_Sheet.png"))
    # Rivet alone: front and 3/4
    for i, r in enumerate(roots):
        r.location = v(0, 0, 0)
        for o in [r, *r.children]:
            o.hide_render = i != 4
    shot(sc, cam, (0, 5, -17), (0, 3.6, 0), 50, 900, 1100, os.path.join(prev, "Rivet_Front.png"))
    shot(sc, cam, (-11, 7, -12), (0.6, 3.6, 0), 50, 900, 1100, os.path.join(prev, "Rivet_ThreeQuarter.png"))
    bpy.data.objects.remove(ground, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "Shopkeepers.blend"))
    print("DONE")


main()
