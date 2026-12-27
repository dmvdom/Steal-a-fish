# Living reefs kit (Living reefs plan, step 1): semi-realistic Blender coral reef pieces and a sea floor
# tile for the underwater zones. Every piece is one mesh per colour ROLE (Coral, CoralTip, Rock, ...),
# so the game recolours the same meshes per zone from a palette (src/shared/ReefModels.luau). The
# template colours are the Shallow Reef pink set.
#
#   blender --background --factory-startup --python make_reefs.py -- "<assets folder>"
#
# Writes assets/models/ReefKit.glb (+ ReefKit_manifest.json, ReefKit_import.luau for Studio),
# src/shared/ReefModels.luau, assets/blender/ReefKit.blend and previews: assets/previews/ReefKit.png
# (every piece in the two Shallow Reef sets + the mesh family recoloured for later zones) and
# assets/previews/ReefKit_Scene.png (a small reef on the floor tile) and _zone_row0-6.png (the zone pieces;
# stitch them into ReefKit_Zones.png with stitch_reef_previews.py, since Blender's Python has no PIL).
# Conventions as build_models.py / make_landmarks.py: Roblox coordinates, 1 unit = 1 stud,
# origin = bottom centre, front = -Z. Nothing collides (scenery must never block a nest or a run).
import bpy, math, random, json, os, sys
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = argv[0] if argv else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROJECT = os.path.dirname(ROOT)
TAU = math.pi * 2
rng = random.Random(23)
TILE = 60.0

# ---------------------------------------------------------------------------------------------
# palettes: role -> sRGB. Shallow Reef sets match the Sunset Lagoon palette (coral pink, sunset
# orange, teal, sand gold, warm cream). Later zones reuse the meshes with their own set.
# ---------------------------------------------------------------------------------------------
BASE = {
    "Coral": (255, 118, 140), "CoralDeep": (205, 72, 108), "CoralTip": (255, 206, 192),
    "Anemone": (255, 168, 120), "AnemoneBase": (200, 90, 110),
    "Grass": (96, 182, 132), "Star": (255, 122, 72), "StarDots": (255, 228, 190),
    "Shell": (244, 228, 206), "Mantle": (50, 196, 196), "Pearl": (255, 246, 236),
    "Rock": (198, 160, 138), "RockDark": (146, 110, 112), "Crust": (255, 150, 96), "Moss": (120, 176, 120),
    "Sand": (244, 226, 188), "SandPatch": (242, 196, 178), "Pebbles": (186, 166, 162),
    "Glass": (90, 216, 200), "GlassWarm": (255, 186, 106), "Rubble": (255, 196, 188), "ShellBits": (250, 240, 224),
    # zone pieces
    "Kelp": (86, 160, 72), "KelpDark": (52, 110, 56), "Bulb": (226, 196, 70),
    "Wood": (146, 104, 72), "WoodDark": (96, 70, 52), "Metal": (66, 68, 76), "Sail": (222, 210, 182), "Gold": (255, 200, 60),
    "Basalt": (58, 50, 52), "Lava": (255, 112, 30),
    "Crystal": (120, 220, 255), "CrystalDeep": (170, 120, 255), "Glow": (90, 255, 220),
    "Bone": (232, 224, 204), "Stalk": (70, 58, 96),
    "Candy": (255, 140, 196), "CandyStripe": (255, 250, 246),
}


def pal(**over):
    p = dict(BASE)
    neon = over.pop("neon", [])
    p.update(over)
    p["neon"] = neon
    return p


DARK_SAND = dict(Sand=(62, 54, 54), SandPatch=(90, 60, 54), Pebbles=(40, 36, 38))
PALETTES = {
    "ShallowPink": pal(),
    "ShallowOrange": pal(Coral=(255, 146, 70), CoralDeep=(214, 96, 52), CoralTip=(255, 222, 162),
                         Anemone=(255, 130, 160), AnemoneBase=(190, 80, 120), Crust=(255, 110, 140),
                         Star=(255, 96, 120), Mantle=(70, 150, 230)),
    "KelpGreen": pal(Coral=(120, 176, 70), CoralDeep=(70, 120, 50), CoralTip=(232, 206, 92),
                     Anemone=(214, 196, 80), AnemoneBase=(80, 110, 60), Crust=(200, 170, 60),
                     Rock=(120, 128, 104), RockDark=(80, 88, 72), Moss=(70, 140, 70), Grass=(70, 150, 80),
                     Sand=(150, 164, 112), SandPatch=(120, 140, 92), Pebbles=(110, 112, 100), Star=(240, 170, 60)),
    "KelpGold": pal(Coral=(232, 190, 70), CoralDeep=(170, 120, 40), CoralTip=(255, 236, 150),
                    Anemone=(140, 200, 90), AnemoneBase=(110, 90, 50), Crust=(120, 180, 70),
                    Rock=(120, 128, 104), RockDark=(80, 88, 72), Moss=(70, 140, 70), Grass=(70, 150, 80),
                    Kelp=(130, 170, 60), KelpDark=(80, 120, 40), Bulb=(255, 210, 80),
                    Sand=(150, 164, 112), SandPatch=(120, 140, 92), Pebbles=(110, 112, 100)),
    "KingdomViolet": pal(Coral=(176, 96, 236), CoralDeep=(120, 60, 180), CoralTip=(255, 220, 90),
                         Anemone=(80, 220, 230), AnemoneBase=(110, 70, 170), Crust=(255, 210, 70),
                         Rock=(236, 190, 200), RockDark=(200, 150, 170), Moss=(120, 200, 160),
                         Sand=(246, 240, 244), SandPatch=(236, 214, 236)),
    "KingdomCyan": pal(Coral=(70, 214, 226), CoralDeep=(40, 140, 170), CoralTip=(255, 120, 200),
                       Anemone=(255, 220, 90), AnemoneBase=(40, 120, 150), Crust=(255, 120, 200),
                       Rock=(236, 190, 200), RockDark=(200, 150, 170), Moss=(120, 200, 160),
                       Sand=(246, 240, 244), SandPatch=(214, 236, 240)),
    "KingdomSun": pal(Coral=(255, 210, 60), CoralDeep=(230, 130, 40), CoralTip=(255, 90, 140),
                      Anemone=(176, 96, 236), AnemoneBase=(200, 110, 60), Crust=(70, 214, 226),
                      Rock=(236, 190, 200), RockDark=(200, 150, 170), Moss=(120, 200, 160),
                      Sand=(246, 240, 244), SandPatch=(250, 230, 210)),
    "WreckRed": pal(Coral=(206, 54, 54), CoralDeep=(140, 30, 40), CoralTip=(255, 140, 116),
                    Anemone=(255, 230, 200), AnemoneBase=(150, 40, 50), Crust=(214, 206, 190),
                    Rock=(120, 126, 136), RockDark=(80, 84, 96), Moss=(90, 120, 100),
                    Sand=(130, 136, 148), SandPatch=(110, 112, 126), Pebbles=(96, 98, 108), Star=(220, 70, 60)),
    "VentEmber": pal(Coral=(255, 94, 40), CoralDeep=(150, 40, 30), CoralTip=(255, 196, 60),
                     Anemone=(255, 150, 40), AnemoneBase=(90, 40, 40), Crust=(255, 120, 40),
                     Rock=(58, 50, 52), RockDark=(34, 30, 32), Moss=(90, 60, 50), Grass=(120, 70, 50),
                     Star=(255, 80, 30), Shell=(120, 100, 96), Mantle=(255, 120, 40),
                     neon=["CoralTip"], **DARK_SAND),
    "CrystalTeal": pal(Coral=(150, 90, 255), CoralDeep=(90, 50, 170), CoralTip=(70, 236, 222),
                       Anemone=(200, 140, 255), AnemoneBase=(70, 50, 120), Crust=(70, 236, 222),
                       Rock=(70, 64, 92), RockDark=(46, 42, 62), Moss=(80, 90, 130), Grass=(80, 120, 160),
                       Shell=(200, 200, 225), Mantle=(70, 236, 222), Crystal=(110, 220, 255), CrystalDeep=(170, 120, 255),
                       Sand=(64, 60, 82), SandPatch=(84, 74, 112), Pebbles=(54, 50, 70),
                       neon=["CoralTip", "Crust", "Crystal", "CrystalDeep", "Mantle"]),
    "AbyssGlow": pal(Coral=(40, 60, 120), CoralDeep=(24, 30, 70), CoralTip=(90, 255, 230),
                     Anemone=(120, 255, 200), AnemoneBase=(30, 40, 80), Crust=(160, 120, 255),
                     Rock=(40, 42, 64), RockDark=(24, 26, 42), Moss=(40, 70, 90), Grass=(40, 90, 110),
                     Shell=(70, 76, 100), Mantle=(140, 80, 255), Star=(255, 80, 220), StarDots=(90, 255, 230),
                     Crystal=(140, 80, 255), CrystalDeep=(40, 230, 255), Glow=(90, 255, 230),
                     Sand=(30, 32, 52), SandPatch=(40, 40, 70), Pebbles=(30, 30, 44),
                     neon=["CoralTip", "Anemone", "Crust", "Mantle", "StarDots", "Crystal", "CrystalDeep"]),
    # Cosmic Depths
    "NebulaPink": pal(Coral=(255, 110, 230), CoralDeep=(150, 60, 190), CoralTip=(255, 240, 140),
                      Anemone=(120, 200, 255), AnemoneBase=(90, 60, 160), Crust=(120, 200, 255),
                      Rock=(80, 66, 130), RockDark=(52, 42, 90), Moss=(120, 90, 200), Grass=(140, 110, 230),
                      Crystal=(255, 120, 255), CrystalDeep=(120, 200, 255), Glow=(255, 240, 140),
                      Sand=(70, 55, 120), SandPatch=(110, 70, 160), Pebbles=(150, 140, 200), Glass=(255, 240, 140),
                      neon=["CoralTip", "Crust", "Crystal", "CrystalDeep"]),
    "NebulaBlue": pal(Coral=(110, 170, 255), CoralDeep=(60, 80, 190), CoralTip=(255, 140, 255),
                      Anemone=(255, 140, 255), AnemoneBase=(60, 60, 150), Crust=(255, 240, 140),
                      Rock=(80, 66, 130), RockDark=(52, 42, 90), Moss=(120, 90, 200), Grass=(110, 140, 230),
                      Crystal=(120, 200, 255), CrystalDeep=(255, 120, 255), Glow=(120, 200, 255),
                      Sand=(70, 55, 120), SandPatch=(60, 70, 150), Pebbles=(150, 140, 200), Glass=(120, 220, 255),
                      neon=["CoralTip", "Crust", "Crystal", "CrystalDeep"]),
    "AsteroidRock": pal(Coral=(150, 150, 170), CoralDeep=(100, 100, 120), CoralTip=(120, 220, 255),
                        Anemone=(200, 140, 255), AnemoneBase=(70, 70, 90), Crust=(120, 220, 255),
                        Rock=(96, 92, 104), RockDark=(60, 58, 68), Moss=(140, 110, 200), Grass=(120, 110, 170),
                        Crystal=(120, 220, 255), CrystalDeep=(200, 140, 255),
                        Sand=(80, 76, 92), SandPatch=(60, 58, 74), Pebbles=(110, 106, 120),
                        neon=["CoralTip", "Crust", "Crystal", "CrystalDeep"]),
    "BlackHole": pal(Coral=(30, 20, 50), CoralDeep=(16, 10, 30), CoralTip=(190, 90, 255),
                     Anemone=(255, 90, 200), AnemoneBase=(20, 14, 34), Crust=(190, 90, 255),
                     Rock=(30, 26, 44), RockDark=(16, 14, 26), Moss=(70, 40, 120), Grass=(60, 40, 110),
                     Crystal=(190, 90, 255), CrystalDeep=(255, 90, 200), Glow=(190, 90, 255), Stalk=(30, 24, 50),
                     Sand=(22, 18, 34), SandPatch=(40, 26, 64), Pebbles=(34, 30, 48),
                     neon=["CoralTip", "Anemone", "Crust", "Crystal", "CrystalDeep"]),
    # Dream Rift
    "CandyPink": pal(Coral=(255, 150, 200), CoralDeep=(240, 100, 160), CoralTip=(255, 255, 255),
                     Anemone=(140, 230, 210), AnemoneBase=(255, 190, 220), Crust=(140, 230, 210),
                     Rock=(255, 210, 230), RockDark=(240, 170, 200), Moss=(140, 230, 210), Grass=(140, 230, 190),
                     Star=(255, 220, 90), Candy=(255, 120, 190), CandyStripe=(255, 255, 255),
                     Kelp=(255, 170, 210), KelpDark=(255, 255, 255), Bulb=(140, 230, 210),
                     Sand=(255, 220, 240), SandPatch=(220, 240, 255), Pebbles=(255, 190, 220), Glass=(140, 230, 210)),
    "CandyMint": pal(Coral=(130, 230, 200), CoralDeep=(80, 190, 170), CoralTip=(255, 255, 255),
                     Anemone=(255, 150, 200), AnemoneBase=(150, 220, 255), Crust=(255, 220, 90),
                     Rock=(220, 240, 255), RockDark=(180, 210, 240), Moss=(255, 190, 220), Grass=(255, 170, 210),
                     Star=(255, 150, 200), Candy=(110, 220, 190), CandyStripe=(255, 255, 255),
                     Kelp=(150, 230, 200), KelpDark=(255, 255, 255), Bulb=(255, 150, 200),
                     Sand=(255, 220, 240), SandPatch=(255, 240, 200), Pebbles=(200, 230, 255), Glass=(255, 150, 200)),
    "GlitchNeon": pal(Coral=(60, 255, 120), CoralDeep=(20, 120, 70), CoralTip=(255, 60, 220),
                      Anemone=(60, 220, 255), AnemoneBase=(30, 40, 60), Crust=(255, 60, 220),
                      Rock=(40, 50, 70), RockDark=(24, 30, 44), Moss=(60, 255, 120), Grass=(60, 220, 255),
                      Crystal=(60, 255, 120), CrystalDeep=(255, 60, 220), Glow=(60, 220, 255), Stalk=(30, 40, 60),
                      Sand=(34, 40, 56), SandPatch=(40, 70, 90), Pebbles=(60, 70, 90), Glass=(60, 255, 120),
                      neon=["CoralTip", "Crust", "Crystal", "CrystalDeep", "Glass"]),
    "VoidWhite": pal(Coral=(24, 24, 30), CoralDeep=(10, 10, 14), CoralTip=(240, 240, 255),
                     Anemone=(240, 240, 255), AnemoneBase=(16, 16, 22), Crust=(200, 200, 255),
                     Rock=(26, 26, 32), RockDark=(12, 12, 16), Moss=(60, 60, 80), Grass=(50, 50, 70),
                     Crystal=(240, 240, 255), CrystalDeep=(160, 160, 255), Glow=(240, 240, 255), Stalk=(20, 20, 28),
                     Sand=(222, 226, 242), SandPatch=(196, 202, 228), Pebbles=(40, 40, 52), Glass=(200, 200, 255),
                     neon=["CoralTip", "Anemone", "Crust", "Crystal", "CrystalDeep", "Glass"]),
    # The Lost Dimension (world 4)
    "AlienGoo": pal(Coral=(150, 70, 210), CoralDeep=(92, 38, 146), CoralTip=(140, 255, 30),
                    Anemone=(255, 60, 190), AnemoneBase=(104, 30, 110), Grass=(70, 170, 90), Star=(140, 240, 50),
                    Shell=(186, 184, 214), Mantle=(120, 240, 60), Rock=(92, 82, 126), RockDark=(56, 48, 86),
                    Crust=(126, 220, 60), Moss=(90, 170, 60), Sand=(108, 98, 142), SandPatch=(88, 74, 124),
                    Pebbles=(58, 50, 88), Glass=(130, 255, 40), Kelp=(110, 60, 190), KelpDark=(66, 34, 120),
                    Crystal=(255, 40, 180), CrystalDeep=(110, 255, 20), Glow=(130, 255, 30), Stalk=(80, 46, 130),
                    neon=["CoralTip", "Crystal", "CrystalDeep", "Glass"]),
    "StarGarden": pal(Coral=(70, 60, 170), CoralDeep=(40, 30, 110), CoralTip=(60, 220, 255),
                      Anemone=(255, 70, 200), AnemoneBase=(70, 26, 110), Grass=(60, 80, 170), Star=(255, 214, 90),
                      Shell=(190, 190, 236), Mantle=(60, 210, 255), Rock=(54, 44, 96), RockDark=(30, 22, 60),
                      Crust=(150, 90, 230), Moss=(80, 60, 170), Sand=(56, 44, 100), SandPatch=(42, 30, 82),
                      Pebbles=(28, 20, 58), Glass=(60, 210, 255), Kelp=(70, 60, 170), KelpDark=(40, 32, 110),
                      Crystal=(30, 190, 255), CrystalDeep=(255, 40, 190), Glow=(50, 210, 255), Stalk=(46, 34, 96),
                      neon=["CoralTip", "Crystal", "CrystalDeep", "Glass"]),
    "FossilAmber": pal(Coral=(226, 140, 52), CoralDeep=(160, 84, 36), CoralTip=(255, 214, 120),
                       Anemone=(86, 190, 150), AnemoneBase=(46, 110, 92), Grass=(104, 156, 62), Star=(214, 96, 50),
                       Rock=(168, 134, 92), RockDark=(112, 84, 58), Crust=(232, 180, 90), Moss=(112, 146, 62),
                       Sand=(212, 178, 120), SandPatch=(188, 148, 90), Pebbles=(140, 112, 80), Mantle=(70, 160, 130),
                       Kelp=(104, 150, 50), KelpDark=(60, 96, 36), Crystal=(255, 150, 24), CrystalDeep=(220, 96, 16),
                       Glass=(255, 170, 60), Glow=(255, 160, 40), Stalk=(90, 70, 40), Bone=(238, 226, 196), neon=["Crystal"]),
    "FossilFern": pal(Coral=(64, 160, 128), CoralDeep=(34, 104, 88), CoralTip=(190, 226, 150),
                      Anemone=(255, 170, 70), AnemoneBase=(176, 96, 40), Grass=(88, 150, 66), Star=(236, 140, 60),
                      Rock=(156, 128, 92), RockDark=(100, 80, 58), Crust=(214, 158, 74), Moss=(96, 140, 62),
                      Sand=(212, 178, 120), SandPatch=(188, 148, 90), Pebbles=(140, 112, 80),
                      Kelp=(84, 148, 64), KelpDark=(44, 92, 46), Crystal=(255, 150, 24), CrystalDeep=(220, 96, 16),
                      Glass=(255, 170, 60), Glow=(255, 160, 40), Stalk=(70, 84, 44), Bone=(238, 226, 196), neon=["Crystal"]),
    "FrostIce": pal(Coral=(140, 206, 250), CoralDeep=(78, 142, 216), CoralTip=(240, 250, 255),
                    Anemone=(176, 150, 250), AnemoneBase=(104, 92, 190), Grass=(110, 190, 206), Star=(255, 130, 166),
                    Rock=(150, 176, 206), RockDark=(94, 120, 162), Crust=(236, 246, 255), Moss=(238, 246, 252),
                    Sand=(234, 243, 251), SandPatch=(200, 224, 243), Pebbles=(150, 180, 208), Mantle=(110, 120, 230),
                    Kelp=(70, 150, 172), KelpDark=(40, 96, 132), Crystal=(30, 160, 255), CrystalDeep=(70, 90, 255),
                    Glass=(150, 225, 255), Glow=(40, 180, 255), Stalk=(90, 120, 172), neon=["Crystal", "CrystalDeep"]),
    "CityCoral": pal(Coral=(255, 116, 96), CoralDeep=(196, 66, 70), CoralTip=(255, 214, 180),
                     Anemone=(255, 196, 76), AnemoneBase=(190, 126, 40), Grass=(64, 156, 130), Star=(255, 196, 66),
                     Rock=(208, 198, 178), RockDark=(152, 144, 134), Crust=(255, 206, 96), Moss=(84, 158, 140),
                     Sand=(226, 214, 186), SandPatch=(202, 188, 158), Pebbles=(174, 162, 142), Mantle=(40, 160, 170),
                     Kelp=(56, 140, 112), KelpDark=(32, 92, 82)),
    "CityTeal": pal(Coral=(44, 172, 176), CoralDeep=(24, 110, 128), CoralTip=(190, 244, 226),
                    Anemone=(255, 130, 110), AnemoneBase=(186, 72, 74), Grass=(64, 156, 130), Star=(255, 120, 90),
                    Rock=(208, 198, 178), RockDark=(152, 144, 134), Crust=(120, 210, 200), Moss=(84, 158, 140),
                    Sand=(226, 214, 186), SandPatch=(202, 188, 158), Pebbles=(174, 162, 142), Mantle=(255, 176, 60),
                    Kelp=(56, 140, 112), KelpDark=(32, 92, 82)),
    "GhostGreen": pal(Coral=(78, 92, 90), CoralDeep=(42, 54, 54), CoralTip=(44, 226, 128),
                      Anemone=(80, 210, 140), AnemoneBase=(34, 62, 54), Grass=(70, 112, 92), Star=(120, 142, 132),
                      StarDots=(190, 210, 196), Shell=(170, 182, 170), Mantle=(50, 140, 100), Rock=(68, 80, 80),
                      RockDark=(42, 50, 52), Crust=(84, 160, 122), Moss=(62, 94, 78), Sand=(94, 108, 102),
                      SandPatch=(72, 86, 82), Pebbles=(52, 62, 60), Glass=(40, 214, 120), Kelp=(52, 94, 70),
                      KelpDark=(30, 58, 46), Wood=(94, 86, 76), WoodDark=(60, 54, 50), Metal=(84, 80, 74),
                      Sail=(150, 162, 152), Crystal=(30, 214, 116), CrystalDeep=(24, 150, 110), Glow=(40, 226, 124),
                      Bone=(214, 214, 196), Stalk=(42, 58, 54), neon=["CoralTip", "Crystal", "Glass"]),
    "StormVolt": pal(Coral=(82, 98, 176), CoralDeep=(46, 54, 114), CoralTip=(255, 214, 24),
                     Anemone=(80, 160, 255), AnemoneBase=(44, 60, 124), Grass=(74, 94, 148), Star=(255, 214, 60),
                     Shell=(180, 188, 214), Mantle=(90, 120, 255), Rock=(64, 70, 104), RockDark=(38, 42, 70),
                     Crust=(110, 128, 200), Moss=(72, 92, 146), Sand=(78, 86, 126), SandPatch=(58, 64, 102),
                     Pebbles=(42, 46, 74), Basalt=(40, 42, 62), Lava=(255, 206, 20), Glass=(40, 130, 255),
                     Kelp=(60, 80, 140), KelpDark=(36, 48, 96), Crystal=(255, 206, 16), CrystalDeep=(36, 120, 255),
                     Glow=(255, 210, 24), Stalk=(52, 58, 94), neon=["CoralTip", "Crystal", "CrystalDeep", "Glass"]),
    "DragonEmber": pal(Coral=(156, 42, 38), CoralDeep=(92, 22, 28), CoralTip=(255, 96, 16),
                       Anemone=(236, 80, 34), AnemoneBase=(92, 26, 24), Grass=(112, 52, 42), Star=(255, 184, 56),
                       Shell=(196, 176, 150), Mantle=(40, 150, 110), Rock=(60, 50, 54), RockDark=(34, 28, 32),
                       Crust=(180, 62, 34), Moss=(92, 42, 38), Sand=(82, 62, 62), SandPatch=(60, 44, 46),
                       Pebbles=(42, 34, 36), Basalt=(44, 38, 42), Lava=(255, 84, 14), Glass=(255, 96, 24),
                       Kelp=(110, 44, 36), KelpDark=(64, 26, 28), Crystal=(20, 190, 120), CrystalDeep=(255, 80, 14),
                       Glow=(255, 92, 18), Stalk=(62, 36, 38), neon=["CoralTip", "Crystal", "CrystalDeep", "Glass"]),
}

ZONES = {
    "Shallow Reef": ["ShallowPink", "ShallowOrange"],
    "Kelp Forest": ["KelpGreen", "KelpGold"],
    "Coral Kingdom": ["KingdomViolet", "KingdomCyan", "KingdomSun", "ShallowPink"],
    "Sunken Ship": ["WreckRed"],
    "Volcanic Vents": ["VentEmber"],
    "Crystal Cave": ["CrystalTeal"],
    "Abyssal Trench": ["AbyssGlow"],
    "Nebula Shallows": ["NebulaPink", "NebulaBlue"],
    "Asteroid Reef": ["AsteroidRock", "NebulaBlue"],
    "Black Hole Trench": ["BlackHole"],
    "Candy Lagoon": ["CandyPink", "CandyMint"],
    "Glitch Fields": ["GlitchNeon"],
    "The Void": ["VoidWhite"],
    "Starship Graveyard": ["AlienGoo"],
    "Fossil Lagoon": ["FossilAmber", "FossilFern"],
    "Frostbite Bay": ["FrostIce"],
    "Sunken City": ["CityCoral", "CityTeal"],
    "Ghost Harbor": ["GhostGreen"],
    "Thunder Reef": ["StormVolt"],
    "Dragon's Deep": ["DragonEmber"],
    "Galaxy's Edge": ["StarGarden"],
}

MATERIAL = {
    "Rock": "Rock", "RockDark": "Rock", "Sand": "Sand", "SandPatch": "Sand", "Pebbles": "Pebble",
    "Shell": "Marble", "ShellBits": "Marble", "Pearl": "Marble", "Moss": "Grass",
    "Wood": "Wood", "WoodDark": "WoodPlanks", "Metal": "Metal", "Sail": "Fabric", "Gold": "Foil",
    "Basalt": "Basalt", "Lava": "Neon", "Glow": "Neon", "Bone": "Marble",
}
TRANSPARENCY = {"Glass": 0.25, "GlassWarm": 0.25, "Crystal": 0.15}

ITEMS = []


def item(name, note, tall, sway=(), extra=None):
    m = bm.Model("Reef" + name, note)
    ITEMS.append((m, {"id": name, "note": note, "tall": tall, "sway": list(sway), "roles": {}, **(extra or {})}))
    return m


def part(m, suffix, role):
    info = next(i for mm, i in ITEMS if mm is m)
    info["roles"][suffix] = role
    return m.part(suffix, PALETTES["ShallowPink"][role], MATERIAL.get(role, "SmoothPlastic"), TRANSPARENCY.get(role, 0.0))


# ---------------------------------------------------------------------------------------------
# geometry helpers (Roblox coords)
# ---------------------------------------------------------------------------------------------
def blob(p, c, r, scale=(1, 1, 1), jitter=0.15, subdiv=2, floor=None, rot=0.0):
    import bmesh
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdiv, radius=1.0)
    mp = {}
    for vert in tmp.verts:
        x, y, z = vert.co
        j = 1 + rng.uniform(-jitter, jitter)
        lx, ly, lz = x * scale[0] * r * j, y * scale[1] * r * j, z * scale[2] * r * j
        lx, lz = bm.roty(lx, lz, rot)
        yy = c[1] + ly
        if floor is not None:
            yy = max(yy, floor)
        mp[vert] = p.v(c[0] + lx, yy, c[2] + lz)
    faces = [p.f([mp[q] for q in face.verts]) for face in tmp.faces]
    tmp.free()
    p._closed(faces)


def up_face(p, pts):
    """Single face whose normal points up (+Y)."""
    a, b, c = Vector(pts[0]), Vector(pts[1]), Vector(pts[2])
    if (b - a).cross(c - a).y < 0:
        pts = list(reversed(pts))
    p.f([p.vv(q) for q in pts])


def grid_surface(p, fn, nu, nv, double=False):
    """Open surface through fn(u, v) -> point; double = both sides (thin shells, leaves)."""
    pts = [[fn(i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)]
    sides = (False, True) if double else (False,)
    for flip in sides:
        vs = [[p.vv(q) for q in row] for row in pts]
        for i in range(nu):
            for j in range(nv):
                quad = [vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]]
                p.f(list(reversed(quad)) if flip else quad)


def ribbon(p, pts, widths, side):
    """Double-sided flat strip along pts, `side` = horizontal direction of its width."""
    side = Vector(side).normalized()
    for flip in (False, True):
        L = [p.vv(Vector(q) - side * w / 2) for q, w in zip(pts, widths)]
        R = [p.vv(Vector(q) + side * w / 2) for q, w in zip(pts, widths)]
        for i in range(len(pts) - 1):
            quad = [L[i], R[i], R[i + 1], L[i + 1]]
            p.f(list(reversed(quad)) if flip else quad)


# ---------------------------------------------------------------------------------------------
# 1. Brain coral: a low dome covered in meandering ridges
# ---------------------------------------------------------------------------------------------
def brain_coral():
    m = item("BrainCoral", "Brain coral dome (about 4 wide, 1.3 tall) covered in meandering ridges. Scale 0.6-2.5.", False)
    body = part(m, "Body", "Coral")
    ridges = part(m, "Ridges", "CoralDeep")
    R, H, CY = 2.0, 1.6, -0.3
    blob(body, (0, CY, 0), 1.0, scale=(R, H, R), jitter=0.03, subdiv=3, floor=0.0)
    for _ in range(28):
        th, ph, hd = rng.uniform(0.05, 1.1), rng.uniform(0, TAU), rng.uniform(0, TAU)
        pts = []
        for _ in range(26):
            hd += rng.uniform(-0.7, 0.7)
            th = min(1.32, max(0.04, th + math.cos(hd) * 0.1))
            ph += math.sin(hd) * 0.1 / max(math.sin(th), 0.3)
            q = (R * 1.01 * math.sin(th) * math.cos(ph), CY + H * 1.01 * math.cos(th), R * 1.01 * math.sin(th) * math.sin(ph))
            if q[1] > 0.12:
                pts.append(q)
            elif len(pts) > 2:
                break
        if len(pts) > 2:
            ridges.tube(pts, 0.14, segs=5)


# ---------------------------------------------------------------------------------------------
# 2. Fan coral: a cupped fan of branches with a thin web between them
# ---------------------------------------------------------------------------------------------
def fan_coral():
    m = item("FanCoral", "Sea fan, about 8 wide and 6 tall: a cupped lattice of branches with a see-through web, on a "
             "little rock. Flat side faces -Z/+Z. Sways (Fan + Web).", True, sway=["Fan", "Web"])
    fan = part(m, "Fan", "Coral")
    web = part(m, "Web", "CoralTip")
    base = part(m, "Base", "Rock")

    def bend(x, y):
        return 0.08 * x * x + 0.04 * y

    def branch(x, y, ang, length, r, depth):
        pts = [(x, y, bend(x, y))]
        cx, cy, a = x, y, ang
        for _ in range(3):
            a += rng.uniform(-0.12, 0.12)
            cx += math.sin(a) * length / 3
            cy += math.cos(a) * length / 3
            pts.append((cx, cy, bend(cx, cy)))
        fan.tube(pts, [r, r * 0.9, r * 0.8, r * 0.72], segs=5)
        if depth > 0:
            for s in (-1, 1):
                branch(cx, cy, a + s * rng.uniform(0.32, 0.5), length * 0.72, r * 0.76, depth - 1)
        else:
            fan.ico(pts[-1], r * 0.9, 1)

    fan.tube([(0, 0.2, 0), (0.05, 0.8, bend(0, 0.8)), (0, 1.3, bend(0, 1.3))], [0.26, 0.24, 0.22], segs=6)
    for a in (-0.62, 0.0, 0.62):
        branch(0, 1.3, a + rng.uniform(-0.08, 0.08), 1.8, 0.17, 3)
    # web: a polar sheet behind the branches, inside the tips' reach
    def web_pt(u, v):
        a = -1.1 + 2.2 * v
        rr = (0.3 + 0.7 * u) * (3.7 + 0.35 * math.sin(5 * a + 0.7))
        x, y = math.sin(a) * rr, 1.3 + math.cos(a) * rr
        return (x, y, bend(x, y) + 0.02)
    grid_surface(web, web_pt, 4, 22, double=True)
    blob(base, (0, 0.1, 0), 0.75, scale=(1.2, 0.7, 1.0), jitter=0.2, subdiv=1, floor=0.0)


# ---------------------------------------------------------------------------------------------
# 3. Branching (staghorn) coral
# ---------------------------------------------------------------------------------------------
def branch_coral():
    m = item("BranchCoral", "Staghorn coral bush, about 6 wide and 5 tall: forked branches with pale tips on a coral foot.", True)
    br = part(m, "Branches", "Coral")
    tips = part(m, "Tips", "CoralTip")
    base = part(m, "Base", "CoralDeep")

    def grow(b, d, length, r, depth):
        d = Vector(d).normalized()
        pts = [Vector(b)]
        for _ in range(4):
            d = (d + Vector((rng.uniform(-0.18, 0.18), 0.2, rng.uniform(-0.18, 0.18)))).normalized()
            pts.append(pts[-1] + d * (length / 4))
        br.tube([tuple(p) for p in pts], [r * (1 - 0.4 * i / 4) for i in range(5)], segs=6)
        if depth > 0:
            for s in (-1, 1):
                side = Vector((d.z, 0, -d.x)) * s
                grow(tuple(pts[-2]), d + side * rng.uniform(0.5, 0.9), length * 0.66, r * 0.72, depth - 1)
        tips.ico(tuple(pts[-1]), r * 0.62, 1)

    blob(base, (0, 0.1, 0), 1.0, scale=(1.5, 0.7, 1.5), jitter=0.18, subdiv=2, floor=0.0)
    for k in range(6):
        a = TAU * k / 6 + rng.uniform(-0.3, 0.3)
        grow((math.cos(a) * 0.5, 0.45, math.sin(a) * 0.5), (math.cos(a) * 0.55, 1, math.sin(a) * 0.55), 2.2, 0.27, 2)


# ---------------------------------------------------------------------------------------------
# 4. Tube coral (organ-pipe sponge): open tubes with pale rims and dark insides
# ---------------------------------------------------------------------------------------------
def tube_coral():
    m = item("TubeCoral", "Cluster of open tube sponges, about 3 wide and 3.5 tall, pale rims and dark insides.", True)
    tubes = part(m, "Tubes", "Coral")
    rims = part(m, "Rims", "CoralTip")
    inside = part(m, "Inside", "CoralDeep")
    for k in range(8):
        a = TAU * k / 7 + rng.uniform(-0.3, 0.3)
        d = 0.0 if k == 0 else rng.uniform(0.55, 1.0)
        r = rng.uniform(0.34, 0.55)
        h = rng.uniform(1.4, 3.5) if k else 3.4
        p0 = Vector((math.cos(a) * d, 0, math.sin(a) * d))
        axis = Vector((math.cos(a) * d * 0.25, 1, math.sin(a) * d * 0.25)).normalized()
        p1 = p0 + axis * h
        tubes.cyl(tuple(p0), tuple(p1), r * 1.05, r, segs=10)
        rims.cyl(tuple(p1 - axis * 0.15), tuple(p1 + axis * 0.12), r * 1.12, r * 1.16, segs=10)
        inside.cyl(tuple(p1 - axis * 0.02), tuple(p1 + axis * 0.13), r * 0.8, r * 0.8, segs=10)


# ---------------------------------------------------------------------------------------------
# 5. Anemone: a column with three rings of curling tentacles
# ---------------------------------------------------------------------------------------------
def anemone():
    m = item("Anemone", "Sea anemone, about 3.5 wide and 2.4 tall, three rings of tentacles. Sways (Tentacles).", False, sway=["Tentacles"])
    col = part(m, "Column", "AnemoneBase")
    disc = part(m, "Disc", "CoralTip")
    ten = part(m, "Tentacles", "Anemone")
    col.cyl((0, 0, 0), (0, 0.9, 0), 0.72, 0.86, segs=12)
    blob(disc, (0, 0.9, 0), 0.75, scale=(1, 0.25, 1), jitter=0.04, subdiv=2)
    for ring, (count, rad) in enumerate(((10, 0.28), (13, 0.5), (16, 0.72))):
        for k in range(count):
            a = TAU * (k + 0.5 * ring) / count
            out = Vector((math.cos(a), 0, math.sin(a)))
            up = Vector((0, 1, 0))
            L = rng.uniform(1.1, 1.5) * (1.1 - 0.12 * ring)
            p0 = Vector((0, 0.92, 0)) + out * rad
            pts = [p0, p0 + (out * 0.25 + up * 0.5) * L, p0 + (out * 0.55 + up * 0.8) * L, p0 + (out * 0.95 + up * 0.88) * L]
            ten.tube([tuple(q) for q in pts], [0.11, 0.09, 0.07, 0.04], segs=5)


# ---------------------------------------------------------------------------------------------
# 6. Sea grass clump
# ---------------------------------------------------------------------------------------------
def sea_grass():
    m = item("SeaGrass", "Clump of sea grass blades, about 3 wide and 4 tall. Sways (Blades).", False, sway=["Blades"])
    bl = part(m, "Blades", "Grass")
    for _ in range(18):
        a, d = rng.uniform(0, TAU), rng.uniform(0, 0.7)
        bx, bz = math.cos(a) * d, math.sin(a) * d
        lean = rng.uniform(0, TAU)
        lx, lz = math.cos(lean), math.sin(lean)
        h = rng.uniform(2.2, 4.2)
        pts, ws = [], []
        for i in range(9):
            t = i / 8
            pts.append((bx + lx * h * t * t * 0.38, h * t * (1 - 0.12 * t), bz + lz * h * t * t * 0.38))
            ws.append(0.3 * (1 - t) + 0.04)
        ribbon(bl, pts, ws, (-lz, 0, lx))


# ---------------------------------------------------------------------------------------------
# 7. Starfish
# ---------------------------------------------------------------------------------------------
def starfish_item():
    m = item("Starfish", "Plump five-armed starfish, about 2.3 across, with pale dots. Lies on the floor.", False)
    body = part(m, "Body", "Star")
    dots = part(m, "Dots", "StarDots")
    R, N = 1.15, 60

    def rad(a):
        return R * (0.3 + 0.7 * abs(math.cos(2.5 * a)) ** 1.5)

    def top(t, a):
        return 0.06 + 0.4 * (1 - t * t) * (0.45 + 0.55 * rad(a) / R)

    ts = [0.25, 0.5, 0.75, 1.0]
    centre = body.v(0, top(0, 0), 0)
    rings = [[body.v(t * rad(TAU * k / N) * math.cos(TAU * k / N), top(t, TAU * k / N), t * rad(TAU * k / N) * math.sin(TAU * k / N)) for k in range(N)] for t in ts]
    bottom = [body.v(rad(TAU * k / N) * math.cos(TAU * k / N), 0, rad(TAU * k / N) * math.sin(TAU * k / N)) for k in range(N)]
    bc = body.v(0, 0, 0)
    faces = []
    for k in range(N):
        k2 = (k + 1) % N
        faces.append(body.f([centre, rings[0][k], rings[0][k2]]))
        for a, b in zip(rings[:-1], rings[1:]):
            faces.append(body.f([a[k], b[k], b[k2], a[k2]]))
        faces.append(body.f([rings[-1][k], bottom[k], bottom[k2], rings[-1][k2]]))
        faces.append(body.f([bc, bottom[k2], bottom[k]]))
    body._closed(faces)
    for k in range(5):
        a = TAU * k / 5
        for t in (0.3, 0.52, 0.74):
            r = rad(a) * t
            dots.ico((math.cos(a) * r, top(t, a) + 0.01, math.sin(a) * r), 0.075, 1)


# ---------------------------------------------------------------------------------------------
# 8. Giant clam
# ---------------------------------------------------------------------------------------------
def clam():
    m = item("Clam", "Giant clam, about 3.3 long and 2.4 tall, open with a bright wavy mantle and a pearl.", False)
    shell = part(m, "Shell", "Shell")
    mantle = part(m, "Mantle", "Mantle")
    pearl = part(m, "Pearl", "Pearl")
    L, W, D = 1.6, 1.1, 0.8

    def valve(sign, hinge_open):
        def fn(u, v):
            x = -L + 2 * L * u
            k = max(0.06, math.sqrt(max(0.0, 1 - (x / L) ** 2)))
            phi = math.pi * v
            rib = 1 + 0.06 * math.cos(v * math.pi * 14)
            y = D + sign * D * k * math.sin(phi) * rib
            z = W * k * math.cos(phi) * rib
            y += 0.12 * math.sin(8 * math.pi * u) * math.cos(phi) ** 2 * k
            if hinge_open:  # rotate about the hinge line (y = D, z = -W*k) by the open angle
                ang = math.radians(58)
                hz = -W * k
                dy, dz = y - D, z - hz
                y = D + dy * math.cos(ang) + dz * math.sin(ang)
                z = hz - dy * math.sin(ang) + dz * math.cos(ang)
            return (x, y, z)
        grid_surface(shell, fn, 20, 12, double=True)

    valve(-1, False)
    valve(1, True)
    blob(mantle, (0, D + 0.04, 0.05), 1.0, scale=(L * 0.9, 0.2, W * 0.84), jitter=0.08, subdiv=2)
    pearl.ico((0.35, D + 0.3, 0.25), 0.27, 2)


# ---------------------------------------------------------------------------------------------
# 9-10. Rock clusters with coral crust and moss
# ---------------------------------------------------------------------------------------------
def crust_and_moss(crust, moss, blobs, n_crust, n_moss):
    for _ in range(n_crust):
        c, r = rng.choice(blobs)
        a, el = rng.uniform(0, TAU), rng.uniform(0.35, 1.3)
        d = Vector((math.cos(a) * math.cos(el), math.sin(el) * 0.75, math.sin(a) * math.cos(el)))
        q = Vector(c) + d * r * 0.92
        if q.y > 0.3:
            blob(crust, tuple(q), rng.uniform(0.22, 0.45), scale=(1, 0.75, 1), jitter=0.08, subdiv=1)
    for _ in range(n_moss):
        c, r = rng.choice(blobs)
        a = rng.uniform(0, TAU)
        q = Vector(c) + Vector((math.cos(a) * 0.4, 0.72, math.sin(a) * 0.4)) * r
        blob(moss, tuple(q), rng.uniform(0.5, 0.8), scale=(1, 0.22, 1), jitter=0.2, subdiv=1)


def rock_cluster():
    m = item("RockCluster", "Low reef rock cluster, about 9 wide and 4 tall, with coral crust and sea moss. The anchor of a reef patch.", True)
    rock = part(m, "Rock", "Rock")
    dark = part(m, "RockDark", "RockDark")
    crust = part(m, "Crust", "Crust")
    moss = part(m, "Moss", "Moss")
    blobs = [((0, 1.2, 0), 2.4), ((2.3, 0.8, 0.6), 1.8), ((-2.1, 0.7, -0.5), 1.9), ((0.7, 0.6, -2.0), 1.5), ((-0.5, 2.4, 0.3), 1.4)]
    for c, r in blobs:
        blob(rock, c, r, scale=(1, 0.75, 1), jitter=0.12, subdiv=3, floor=0.0, rot=rng.uniform(0, TAU))
    for _ in range(8):
        a = rng.uniform(0, TAU)
        blob(dark, (math.cos(a) * 3.2, 0.2, math.sin(a) * 2.4), rng.uniform(0.45, 0.85), scale=(1, 0.7, 1), jitter=0.25, subdiv=1, floor=0.0)
    crust_and_moss(crust, moss, blobs, 16, 7)


def rock_spire():
    m = item("RockSpire", "Tall reef rock, about 5 wide and 7 tall, stacked ledges with coral crust and moss. For zone edges.", True)
    rock = part(m, "Rock", "Rock")
    dark = part(m, "RockDark", "RockDark")
    crust = part(m, "Crust", "Crust")
    moss = part(m, "Moss", "Moss")
    blobs = [((0, 1.0, 0), 2.0), ((0.4, 2.8, 0.2), 1.6), ((-0.2, 4.4, -0.2), 1.25), ((0.3, 5.8, 0.1), 0.9)]
    for c, r in blobs:
        blob(rock, c, r, scale=(1, 0.7, 1), jitter=0.12, subdiv=3, floor=0.0, rot=rng.uniform(0, TAU))
    for _ in range(5):
        a = rng.uniform(0, TAU)
        blob(dark, (math.cos(a) * 2.2, 0.2, math.sin(a) * 2.2), rng.uniform(0.4, 0.75), scale=(1, 0.7, 1), jitter=0.25, subdiv=1, floor=0.0)
    crust_and_moss(crust, moss, blobs, 14, 6)


# ---------------------------------------------------------------------------------------------
# 11. Sea floor tile (60 x 60, tileable): rippled sand, pink sand patches, shells, sea glass,
#     pebbles and coral rubble
# ---------------------------------------------------------------------------------------------
def sand_h(u, v):
    warp = 0.8 * math.sin(TAU * (2 * u + v))
    ripple = ((math.sin(TAU * (8 * u + 3 * v) + warp) + 1) / 2) ** 2
    dune = 0.12 * math.sin(TAU * (u + v)) * math.cos(TAU * (2 * u - v))
    return 0.14 + dune + 0.22 * ripple


def floor_y(x, z):
    return sand_h((x + TILE / 2) / TILE, (z + TILE / 2) / TILE)


def floor_tile():
    m = item("Floor", "Tileable 60x60 sea floor: rippled sand with pink coral-sand patches, shells, sea glass, pebbles and "
             "coral rubble. Lay it edge to edge over a zone's flat floor (heights 0-0.5).", False, extra={"tile": TILE})
    sand = part(m, "Sand", "Sand")
    patch = part(m, "Patches", "SandPatch")
    shells = part(m, "Shells", "ShellBits")
    pink = part(m, "Rubble", "Rubble")
    glass = part(m, "Glass", "Glass")
    warm = part(m, "GlassWarm", "GlassWarm")
    peb = part(m, "Pebbles", "Pebbles")
    bm.heightfield(sand, TILE, 48, sand_h, zjit=0.02, xyjit=0.2, seed=31)
    M = TILE / 2 - 2

    def rnd(margin=0.0):
        return rng.uniform(-M + margin, M - margin), rng.uniform(-M + margin, M - margin)

    # coral-sand patches (follow the ripples, lifted a little)
    for _ in range(5):
        r0 = rng.uniform(3.0, 6.5)
        cx, cz = rnd(r0)
        ph = [rng.uniform(0, TAU) for _ in range(3)]
        N, RINGS = 22, 3
        def pt(ring, k):
            a = TAU * k / N
            rr = r0 * (1 + 0.22 * math.sin(3 * a + ph[0]) + 0.12 * math.sin(5 * a + ph[1])) * ring / RINGS
            x, z = cx + math.cos(a) * rr, cz + math.sin(a) * rr
            return (x, floor_y(x, z) + 0.07, z)
        c = (cx, floor_y(cx, cz) + 0.07, cz)
        for k in range(N):
            up_face(patch, [c, pt(1, k), pt(1, k + 1)])
            for ring in range(1, RINGS):
                up_face(patch, [pt(ring, k), pt(ring + 1, k), pt(ring + 1, k + 1), pt(ring, k + 1)])

    def scallop(p, x, z, size, rot):
        y = floor_y(x, z)
        hinge = (x, y + 0.06, z)
        K = 8
        arc, mid = [], []
        for k in range(K + 1):
            a = rot + math.radians(-70 + 140 * k / K)
            rr = size * (1.0 if k % 2 == 0 else 0.92)
            arc.append((x + math.sin(a) * rr, y + 0.03, z + math.cos(a) * rr))
            mid.append((x + math.sin(a) * rr * 0.55, y + 0.13 + (0.03 if k % 2 == 0 else 0), z + math.cos(a) * rr * 0.55))
        for k in range(K):
            up_face(p, [hinge, mid[k], mid[k + 1]])
            up_face(p, [mid[k], arc[k], arc[k + 1], mid[k + 1]])

    for _ in range(14):
        x, z = rnd(1)
        scallop(shells, x, z, rng.uniform(0.35, 0.6), rng.uniform(0, TAU))
    for _ in range(8):
        x, z = rnd(1)
        scallop(pink, x, z, rng.uniform(0.3, 0.5), rng.uniform(0, TAU))
    for _ in range(8):  # cone shells lying on their side
        x, z = rnd(1)
        a = rng.uniform(0, TAU)
        y = floor_y(x, z) + 0.12
        L = rng.uniform(0.5, 0.8)
        shells.cyl((x, y, z), (x + math.cos(a) * L, y + 0.02, z + math.sin(a) * L), 0.2, 0.02, segs=7)
    for _ in range(10):  # coral rubble twigs
        x, z = rnd(1)
        a = rng.uniform(0, TAU)
        y = floor_y(x, z) + 0.06
        L = rng.uniform(0.6, 1.1)
        mx, mz = x + math.cos(a) * L / 2 + rng.uniform(-0.2, 0.2), z + math.sin(a) * L / 2 + rng.uniform(-0.2, 0.2)
        pink.tube([(x, y, z), (mx, y + 0.05, mz), (x + math.cos(a) * L, y, z + math.sin(a) * L)], [0.09, 0.08, 0.06], segs=5)
    for p, n in ((glass, 11), (warm, 6)):  # sea glass, half buried
        for _ in range(n):
            x, z = rnd(1)
            p.cbox(x, floor_y(x, z) - 0.04, z, rng.uniform(0.35, 0.55), 0.16, rng.uniform(0.25, 0.4), cut=0.08, bevel=0.05, rot=rng.uniform(0, TAU))
    for _ in range(9):  # pebble groups
        gx, gz = rnd(2)
        for _ in range(rng.randint(2, 5)):
            x, z = gx + rng.uniform(-1, 1), gz + rng.uniform(-1, 1)
            blob(peb, (x, floor_y(x, z), z), rng.uniform(0.16, 0.34), scale=(1, 0.55, 1), jitter=0.15, subdiv=1)


# ---------------------------------------------------------------------------------------------
# Zone signature pieces (step 3). Same role system: every zone recolours them from its palette.
# ---------------------------------------------------------------------------------------------
def lumpy_column(p, base, top, r0, r1, n=6, jitter=0.15, floor=0.0):
    """A lumpy tapering column of blobs from base to top."""
    b, t = Vector(base), Vector(top)
    for k in range(n):
        f = k / max(1, n - 1)
        c = b.lerp(t, f) + Vector((rng.uniform(-0.2, 0.2), 0, rng.uniform(-0.2, 0.2))) * r0
        r = r0 + (r1 - r0) * f
        blob(p, tuple(c), r, scale=(1, 0.9, 1), jitter=jitter, subdiv=2, floor=floor)


def kelp_tall():
    m = item("KelpTall", "Clump of three giant kelp stalks, 12-18 tall, with long blades and golden floats. Sways (Stipe, Blades, Bulbs).",
             True, sway=["Stipe", "Blades", "Bulbs"])
    stipe = part(m, "Stipe", "KelpDark")
    blades = part(m, "Blades", "Kelp")
    bulbs = part(m, "Bulbs", "Bulb")
    for k in range(3):
        a = TAU * k / 3 + rng.uniform(-0.4, 0.4)
        bx, bz = math.cos(a) * 0.9, math.sin(a) * 0.9
        H = rng.uniform(12, 18)
        ph = rng.uniform(0, TAU)
        pts = []
        for i in range(13):
            t = i / 12
            pts.append((bx + math.sin(t * 4 + ph) * 0.8 * t, H * t, bz + math.cos(t * 3 + ph) * 0.6 * t))
        stipe.tube(pts, [0.22 - 0.1 * i / 12 for i in range(13)], segs=6)
        for i in range(2, 12):
            q = Vector(pts[i])
            side = 1 if i % 2 == 0 else -1
            ang = a + side * 1.3 + rng.uniform(-0.3, 0.3)
            d = Vector((math.cos(ang), 0, math.sin(ang)))
            L = rng.uniform(2.4, 3.6) * (1.1 - 0.4 * i / 12)
            bulbs.ico(tuple(q + d * 0.25), 0.28, 1)
            bp = [tuple(q + d * (0.3 + L * s) + Vector((0, L * s * 0.7 - 0.25 * L * s * s, 0))) for s in (0, 0.25, 0.5, 0.75, 1.0)]
            ribbon(blades, bp, [0.25, 0.75, 0.85, 0.6, 0.1], (-d.z, 0.0, d.x))
        blades.ico(pts[-1], 0.3, 1)
    blob(stipe, (0, 0.1, 0), 0.9, scale=(1.4, 0.5, 1.4), jitter=0.2, subdiv=1, floor=0.0)


def coral_spire():
    m = item("CoralSpire", "Towering coral spire, about 15 tall: a lumpy pillar with branching arms, crust and pale tips. Coral Kingdom landmark.", True)
    sp = part(m, "Spire", "Coral")
    arms = part(m, "Arms", "CoralDeep")
    tips = part(m, "Tips", "CoralTip")
    crust = part(m, "Crust", "Crust")
    blobs = []
    lean = Vector((rng.uniform(-0.15, 0.15), 1, rng.uniform(-0.15, 0.15))).normalized()
    for k in range(9):
        f = k / 8
        c = lean * (14 * f) + Vector((math.sin(f * 5) * 0.6, 0, math.cos(f * 4) * 0.5))
        r = 2.6 - 1.9 * f
        blob(sp, tuple(c), r, scale=(1, 0.95, 1), jitter=0.12, subdiv=2, floor=0.0)
        blobs.append((tuple(c), r))
    tips.ico(tuple(lean * 15.2), 0.7, 2)
    for k in range(8):
        c, r = blobs[rng.randint(1, 7)]
        a = rng.uniform(0, TAU)
        d = Vector((math.cos(a), 0.9, math.sin(a))).normalized()
        b = Vector(c) + Vector((math.cos(a), 0, math.sin(a))) * r * 0.8
        pts = [b, b + d * 1.3, b + d * 2.2 + Vector((0, 1.2, 0)), b + d * 2.6 + Vector((0, 2.4, 0))]
        arms.tube([tuple(q) for q in pts], [0.5, 0.42, 0.35, 0.28], segs=7)
        tips.ico(tuple(pts[-1]), 0.4, 1)
    crust_and_moss(crust, crust, blobs, 18, 0)


def coral_arch():
    m = item("CoralArch", "Coral-rock arch, about 18 wide and 12 tall with ~11 clear underneath (nothing collides, swim straight through). Coral Kingdom landmark.", True)
    rock = part(m, "Rock", "Rock")
    coral = part(m, "Coral", "Coral")
    tips = part(m, "Tips", "CoralTip")
    moss = part(m, "Moss", "Moss")
    blobs = []
    R = 7.5
    for k in range(15):
        a = math.pi * k / 14
        c = (math.cos(a) * R, math.sin(a) * R * 1.2 + 0.6, rng.uniform(-0.3, 0.3))
        r = 2.0 - 0.6 * math.sin(a)
        blob(rock, c, r, scale=(1, 1, 1.1), jitter=0.15, subdiv=2, floor=0.0)
        blobs.append((c, r))
    for _ in range(9):
        c, r = rng.choice(blobs[3:12])
        base = Vector(c) + Vector((0, r * 0.85, 0))
        for s in range(3):
            a = rng.uniform(0, TAU)
            d = Vector((math.cos(a) * 0.5, 1, math.sin(a) * 0.5)).normalized()
            pts = [base, base + d * 0.9, base + d * 1.8 + Vector((math.cos(a) * 0.3, 0, math.sin(a) * 0.3))]
            coral.tube([tuple(q) for q in pts], [0.3, 0.24, 0.18], segs=6)
            tips.ico(tuple(pts[-1]), 0.26, 1)
    crust_and_moss(moss, moss, blobs, 0, 10)


def shipwreck():
    m = item("Shipwreck", "Sunken ship, about 44 long: a tilted broken hull with exposed ribs, a snapped mast with a torn sail, "
             "barnacles and red coral. Sunken Ship landmark (nothing collides).", True)
    hull = part(m, "Hull", "WoodDark")
    planks = part(m, "Planks", "Wood")
    mast = part(m, "Mast", "Wood")
    sail = part(m, "Sail", "Sail")
    metal = part(m, "Metal", "Metal")
    crust = part(m, "Barnacles", "Crust")
    coral = part(m, "Coral", "Coral")
    L, Wd, D = 22.0, 6.0, 6.5
    tilt = math.radians(14)

    def T(x, y, z):  # roll the ship onto its side a little, sunk 1.5 into the floor
        yy, zz = y * math.cos(tilt) - z * math.sin(tilt), y * math.sin(tilt) + z * math.cos(tilt)
        return (x, yy - 1.5 + 2.5, zz)

    def hull_pt(u, v):
        x = -L + 2 * L * u
        k = max(0.12, 1 - abs(x / L) ** 2.2)
        bow = 1 + 0.35 * max(0, x / L)
        phi = math.pi * v
        z = Wd * k * math.cos(phi)
        y = D - D * math.sin(phi) * k ** 0.5 * bow * 0.9
        return T(x, y, z)

    NU, NV = 28, 12
    pts = [[hull_pt(i / NU, j / NV) for j in range(NV + 1)] for i in range(NU + 1)]
    hole = lambda i, j: 15 <= i <= 22 and j <= 5 and not (i in (15, 22) or j == 0)
    for flip in (False, True):
        vs = [[hull.vv(q) for q in row] for row in pts]
        for i in range(NU):
            for j in range(NV):
                if hole(i, j):
                    continue
                quad = [vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]]
                hull.f(list(reversed(quad)) if flip else quad)
    # exposed ribs across the hole
    for i in range(16, 22, 2):
        planks.tube([pts[i][j] for j in range(0, 7)], 0.22, segs=5)
    # deck planks over the front half and the rail
    for i in range(0, 14):
        a, b = pts[i], pts[i + 1]
        x0, x1 = a[0][0], b[0][0]
        k = max(0.12, 1 - abs(((x0 + x1) / 2) / L) ** 2.2)
        y0 = D - 0.05
        c0, c1 = T(x0, y0, -Wd * k * 0.92), T(x0, y0, Wd * k * 0.92)
        planks.dquad(c0, c1, T(x1, y0, Wd * k * 0.92), T(x1, y0, -Wd * k * 0.92))
    # raised stern cabin with dark windows, and a bowsprit
    for (x0, x1, h, w) in ((-21.0, -13.0, 4.5, 4.6), (-20.0, -15.0, 2.6, 3.6)):
        y0 = D - 0.1 + (0 if h > 3 else 4.4)
        corners = [T(x0, y0, -w), T(x1, y0, -w), T(x1, y0, w), T(x0, y0, w)]
        tops = [T(x0, y0 + h, -w), T(x1, y0 + h, -w), T(x1, y0 + h, w), T(x0, y0 + h, w)]
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
            hull.dquad(corners[a], corners[b], tops[b], tops[a])
        planks.dquad(*tops)
    for z in (-3.0, -1.0, 1.0, 3.0):
        metal.dquad(T(-13.05, D + 1.2, z - 0.5), T(-13.05, D + 1.2, z + 0.5), T(-13.05, D + 2.6, z + 0.5), T(-13.05, D + 2.6, z - 0.5))
    mast.cyl(T(20.5, D + 0.5, 0), T(28.0, D + 3.6, 0), 0.35, 0.18, segs=6)
    hull.tube([pts[i][0] for i in range(NU + 1)], 0.3, segs=5)
    hull.tube([pts[i][NV] for i in range(NU + 1)], 0.3, segs=5)
    # snapped mast + torn sail
    mb = Vector(T(-4, D, 0))
    up = Vector(T(0, 1, 0)) - Vector(T(0, 0, 0))
    mt = mb + up * 14
    mast.cyl(tuple(mb), tuple(mt), 0.55, 0.42, segs=8)
    yard = mt - up * 2.5
    side = Vector((0, 0, 1))
    mast.cyl(tuple(yard - side * 6), tuple(yard + side * 6), 0.25, 0.25, segs=6)
    mast.cyl(tuple(mt), tuple(mt + Vector((2.5, 1.2, 0.6))), 0.42, 0.2, segs=6)  # splintered top
    def sail_pt(u, v):
        q = yard + side * (-5.5 + 11 * u) - up * (8 * v) + Vector((0.9 * math.sin(math.pi * v) + 0.3 * math.sin(u * 9), 0, 0))
        return tuple(q)
    srows = [[sail_pt(i / 10, j / 8) for j in range(9)] for i in range(11)]
    for flip in (False, True):
        vs = [[sail.vv(q) for q in row] for row in srows]
        for i in range(10):
            for j in range(8):
                if j >= 5 and (i * 7 + j * 3) % 5 < 2:  # torn holes at the bottom
                    continue
                quad = [vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]]
                sail.f(list(reversed(quad)) if flip else quad)
    # cannons poking from the side, a few portholes, barnacles and red coral
    for x in (-12, -6, 0, 6):
        k = max(0.12, 1 - abs(x / L) ** 2.2)
        p0 = Vector(T(x, D * 0.55, Wd * k * 0.98))
        metal.cyl(tuple(p0), tuple(p0 + Vector((0, 0.15, 1.6))), 0.42, 0.34, segs=8)
    for _ in range(40):
        i, j = rng.randint(1, NU - 1), rng.randint(2, NV - 2)
        if hole(i, j):
            continue
        blob(crust, pts[i][j], rng.uniform(0.18, 0.4), scale=(1, 0.7, 1), jitter=0.1, subdiv=1)
    for _ in range(10):
        i = rng.randint(2, NU - 2)
        base = Vector(pts[i][rng.choice((1, NV - 1))])
        for s in range(3):
            a = rng.uniform(0, TAU)
            d = Vector((math.cos(a) * 0.6, 1, math.sin(a) * 0.6)).normalized()
            q = [base, base + d * 0.8, base + d * 1.6]
            coral.tube([tuple(x) for x in q], [0.22, 0.17, 0.12], segs=5)


def barrel():
    m = item("Barrel", "Old wooden barrel lying half-buried, about 2.4 long, with iron hoops.", False)
    wood = part(m, "Wood", "Wood")
    metal = part(m, "Metal", "Metal")
    N = 8
    for i in range(N):
        t0, t1 = i / N, (i + 1) / N
        r0 = 0.9 + 0.18 * math.sin(math.pi * t0)
        r1 = 0.9 + 0.18 * math.sin(math.pi * t1)
        wood.cyl((-1.2 + 2.4 * t0, 1.0, 0), (-1.2 + 2.4 * t1, 1.0, 0), r0, r1, segs=12, caps=(i in (0, N - 1)))
    for t in (0.12, 0.5, 0.88):
        r = 0.9 + 0.18 * math.sin(math.pi * t) + 0.04
        x = -1.2 + 2.4 * t
        metal.cyl((x - 0.08, 1.0, 0), (x + 0.08, 1.0, 0), r, r, segs=12)


def crate():
    m = item("Crate", "Wooden cargo crate, about 2.6 a side, with dark plank edges. Sinks a little into the floor.", False)
    wood = part(m, "Wood", "Wood")
    dark = part(m, "Edges", "WoodDark")
    wood.cbox(0, 0, 0, 2.5, 2.5, 2.5, cut=0.05, bevel=0.05)
    for sx in (-1, 1):
        for sz in (-1, 1):
            dark.cbox(sx * 1.2, 0, sz * 1.2, 0.3, 2.6, 0.3, cut=0.04, bevel=0.03)
    for y in (0.0, 2.35):
        dark.cbox(0, y, -1.27, 2.6, 0.25, 0.08, cut=0.02, bevel=0.0)
        dark.cbox(0, y, 1.27, 2.6, 0.25, 0.08, cut=0.02, bevel=0.0)


def cannon():
    m = item("Cannon", "Fallen ship's cannon on a broken wooden carriage, about 4 long.", False)
    metal = part(m, "Metal", "Metal")
    wood = part(m, "Wood", "WoodDark")
    wood.cbox(0, 0.3, 0, 2.6, 0.7, 1.4, cut=0.08, bevel=0.06)
    for sx in (-0.9, 0.9):
        for sz in (-0.8, 0.8):
            wood.cyl((sx, 0.45, sz), (sx, 0.45, sz + (0.2 if sz > 0 else -0.2)), 0.45, 0.45, segs=10)
    metal.cyl((-1.6, 1.25, 0), (2.4, 1.35, 0), 0.55, 0.38, segs=12)
    metal.cyl((2.3, 1.35, 0), (2.55, 1.35, 0), 0.46, 0.46, segs=12)
    metal.ico((-1.75, 1.25, 0), 0.4, 1)
    for x in (-1.0, 0.4, 1.6):
        metal.cyl((x - 0.07, 1.3, 0), (x + 0.07, 1.3, 0), 0.6 - 0.05 * x, 0.6 - 0.05 * x, segs=12)


def anchor():
    m = item("Anchor", "Big rusty anchor leaning on the floor with a run of chain, about 6 tall.", True)
    metal = part(m, "Metal", "Metal")
    crust = part(m, "Barnacles", "Crust")
    lean = Vector((0.35, 1, 0)).normalized()
    b = Vector((0, 0.9, 0))
    top = b + lean * 5.2
    metal.cyl(tuple(b), tuple(top), 0.28, 0.24, segs=8)
    metal.cyl(tuple(top - lean * 0.9 + Vector((0, 0, -1.4))), tuple(top - lean * 0.9 + Vector((0, 0, 1.4))), 0.18, 0.18, segs=6)
    ring = [tuple(top + lean * 0.5 + Vector((math.cos(a) * 0.5, math.sin(a) * 0.5, 0))) for a in [TAU * k / 12 for k in range(12)]]
    metal.tube(ring, 0.1, segs=5, loop=True)
    arms = [tuple(b + Vector((math.cos(a) * 2.0, 1.4 - math.sin(a) * 1.6, 0))) for a in [math.radians(d) for d in range(200, 341, 14)]]
    metal.tube(arms, 0.24, segs=7)
    for q in (arms[0], arms[-1]):
        metal.cyl(q, tuple(Vector(q) + Vector((0, 0.7, 0))), 0.3, 0.02, segs=6)
    for k in range(9):  # chain links lying away from the ring
        c = Vector((3.0 + k * 0.62, 0.15, 0.4 * math.sin(k)))
        rot = (k % 2) * math.pi / 2
        link = [tuple(c + Vector((math.cos(a) * 0.38, math.sin(a) * 0.2 * math.cos(rot) + 0.2, math.sin(a) * 0.2 * math.sin(rot)))) for a in [TAU * j / 10 for j in range(10)]]
        metal.tube(link, 0.07, segs=4, loop=True)
    for _ in range(12):
        f = rng.uniform(0, 1)
        q = b + lean * 5 * f + Vector((rng.uniform(-0.25, 0.25), 0, rng.uniform(-0.25, 0.25)))
        blob(crust, tuple(q), rng.uniform(0.1, 0.22), jitter=0.1, subdiv=1)


def treasure():
    m = item("Treasure", "Half-open treasure chest spilling gold coins, about 3 wide.", False)
    wood = part(m, "Wood", "Wood")
    metal = part(m, "Metal", "Metal")
    gold = part(m, "Gold", "Gold")
    wood.cbox(0, 0, 0, 3.0, 1.5, 1.9, cut=0.08, bevel=0.06)
    for x in (-1.2, 1.2):
        metal.cbox(x, 0, 0, 0.18, 1.55, 1.98, cut=0.03, bevel=0.02)
    # lid hinged at the back, open ~60 degrees
    ang = math.radians(62)
    def lid(u, v):
        x = -1.5 + 3.0 * u
        a = math.pi * v
        lz, ly = -0.95 + 0.95 * (1 - math.cos(a)), 0.45 * math.sin(a)
        dz, dy = lz + 0.95, ly
        z = -0.95 + dz * math.cos(ang) - dy * math.sin(ang)
        y = 1.5 + dz * math.sin(ang) + dy * math.cos(ang)
        return (x, y, z)
    grid_surface(wood, lid, 6, 8, double=True)
    gold.ico((0, 1.45, 0), 1.0, 2, scale=(1.35, 0.35, 0.8), jitter=0.15)
    for _ in range(18):
        a, d = rng.uniform(0, TAU), rng.uniform(1.4, 2.6)
        x, z = math.cos(a) * d, math.sin(a) * d * 0.7 - 0.3
        if abs(x) < 1.6 and abs(z) < 1.0:
            z += 1.4
        gold.cyl((x, 0.02, z), (x + 0.02, 0.14, z), 0.22, 0.22, segs=8)


def vent_chimney():
    m = item("VentChimney", "Hydrothermal vent chimney, about 10 tall: knobbly basalt with glowing lava cracks and a glowing mouth "
             "(put smoke / bubbles at the top). Volcanic Vents landmark.", True, extra={"mouth": True})
    bas = part(m, "Basalt", "Basalt")
    lava = part(m, "Lava", "Lava")
    blobs = []
    for k in range(8):
        f = k / 7
        c = (math.sin(f * 3) * 0.5, f * 9.0, math.cos(f * 2.5) * 0.4)
        r = 2.6 - 1.5 * f
        blob(bas, c, r, scale=(1, 0.8, 1), jitter=0.2, subdiv=2, floor=0.0)
        blobs.append((c, r))
    top = Vector(blobs[-1][0]) + Vector((0, blobs[-1][1] * 0.7, 0))
    lava.cyl(tuple(top - Vector((0, 0.3, 0))), tuple(top + Vector((0, 0.25, 0))), 0.75, 0.6, segs=10)
    for _ in range(9):  # lava seams running down the sides
        c, r = rng.choice(blobs[:6])
        a = rng.uniform(0, TAU)
        q0 = Vector(c) + Vector((math.cos(a), 0, math.sin(a))) * r * 0.97
        pts = [q0 + Vector((math.cos(a) * 0.05 * s, -0.5 * s, math.sin(a) * 0.05 * s)) for s in range(4)]
        lava.tube([tuple(p) for p in pts], 0.12, segs=4)
    for _ in range(6):
        a, d = rng.uniform(0, TAU), rng.uniform(2.5, 4)
        blob(bas, (math.cos(a) * d, 0.1, math.sin(a) * d), rng.uniform(0.5, 1.0), scale=(1, 0.6, 1), jitter=0.25, subdiv=1, floor=0.0)


def basalt_columns():
    m = item("BasaltColumns", "Cluster of hexagonal basalt columns, 2-8 tall, about 7 wide. Volcanic Vents.", True)
    bas = part(m, "Basalt", "Basalt")
    top = part(m, "Tops", "RockDark")
    for k in range(13):
        a, d = rng.uniform(0, TAU), rng.uniform(0, 3.0) if k else 0
        cx, cz = math.cos(a) * d, math.sin(a) * d
        h = rng.uniform(2, 8) * (1 - d / 5)
        r = rng.uniform(0.7, 1.0)
        bas.cyl((cx, 0, cz), (cx, h, cz), r, r, segs=6, phase=rng.uniform(0, 1))
        top.cyl((cx, h, cz), (cx, h + 0.15, cz), r * 0.95, r * 0.85, segs=6)


def lava_crack():
    m = item("LavaCrack", "Glowing lava crack in the floor, about 12 long and 0.3 tall, with a dark rim.", False)
    lava = part(m, "Lava", "Lava")
    rim = part(m, "Rim", "Basalt")
    pts = []
    x = -6.0
    z = 0.0
    while x < 6:
        pts.append((x, z))
        x += rng.uniform(0.6, 1.2)
        z = max(-1.5, min(1.5, z + rng.uniform(-0.6, 0.6)))
    for (x0, z0), (x1, z1) in zip(pts[:-1], pts[1:]):
        w0 = 0.25 + 0.2 * rng.random()
        up_face(lava, [(x0, 0.12, z0 - w0), (x1, 0.12, z1 - w0), (x1, 0.12, z1 + w0), (x0, 0.12, z0 + w0)])
        for s in (-1, 1):
            rim.cbox((x0 + x1) / 2, 0, (z0 + z1) / 2 + s * (w0 + 0.25), abs(x1 - x0) + 0.4, 0.25, 0.4, cut=0.05, bevel=0.05,
                     rot=-math.atan2(z1 - z0, x1 - x0))


def crystal_cluster():
    m = item("CrystalCluster", "Cluster of pointed hexagonal crystals on a rock, about 5 wide and 6 tall. Glows in cave / trench palettes.", True)
    cr = part(m, "Crystals", "Crystal")
    cr2 = part(m, "CrystalsDeep", "CrystalDeep")
    rock = part(m, "Rock", "RockDark")
    blob(rock, (0, 0.2, 0), 1.6, scale=(1.3, 0.55, 1.2), jitter=0.2, subdiv=2, floor=0.0)
    for k in range(9):
        a = TAU * k / 9 + rng.uniform(-0.2, 0.2)
        tiltv = 0.0 if k == 0 else rng.uniform(0.25, 0.65)
        d = Vector((math.cos(a) * tiltv, 1, math.sin(a) * tiltv)).normalized()
        b = Vector((math.cos(a) * 0.6 * (k > 0), 0.4, math.sin(a) * 0.6 * (k > 0)))
        h = rng.uniform(2.5, 5.5) if k else 6.0
        r = rng.uniform(0.35, 0.6)
        p = cr if k % 3 else cr2
        p.cyl(tuple(b), tuple(b + d * h), r, r * 0.9, segs=6)
        p.cyl(tuple(b + d * h), tuple(b + d * (h + r * 1.8)), r * 0.9, 0.01, segs=6)


def stalagmite():
    m = item("Stalagmite", "Rock stalagmite, about 8 tall, ringed with drips. Flip it to hang from a ceiling (Stalactite).", True)
    rock = part(m, "Rock", "Rock")
    drips = part(m, "Drips", "RockDark")
    for k in range(8):
        f = k / 6
        blob(rock, (math.sin(f * 3) * 0.3, f * 7.0, 0), 1.9 * (1 - f) + 0.3, scale=(1, 0.9, 1), jitter=0.15, subdiv=2, floor=0.0)
    for k in range(5):
        y = 0.8 + k * 1.3
        r = 1.9 * (1 - y / 7) + 0.45
        drips.cyl((0, y, 0), (0, y + 0.25, 0), r, r * 0.95, segs=10)


def glow_mushroom():
    m = item("GlowMushroom", "Little clump of four glowing mushrooms, about 3 wide and 3 tall.", False)
    stem = part(m, "Stems", "Shell")
    cap = part(m, "Caps", "Crystal")
    spots = part(m, "Spots", "Glow")
    for k in range(4):
        a, d = TAU * k / 4 + rng.uniform(-0.3, 0.3), 0.0 if k == 0 else rng.uniform(0.7, 1.2)
        x, z = math.cos(a) * d, math.sin(a) * d
        h = 2.6 if k == 0 else rng.uniform(1.0, 2.0)
        r = 1.0 if k == 0 else rng.uniform(0.5, 0.8)
        stem.cyl((x, 0, z), (x, h, z), 0.2 * r + 0.08, 0.15 * r + 0.06, segs=8)
        cap.ico((x, h, z), r, 2, scale=(1, 0.5, 1), jitter=0.04)
        for s in range(5):
            b = TAU * s / 5 + k
            spots.ico((x + math.cos(b) * r * 0.55, h + r * 0.38, z + math.sin(b) * r * 0.55), 0.11 * r + 0.04, 1)


def whale_skull():
    m = item("WhaleSkull", "Giant whale skull, about 16 long, lying on the floor with dark eye sockets. Abyssal Trench.", True)
    bone = part(m, "Bone", "Bone")
    dark = part(m, "Sockets", "RockDark")
    blob(bone, (0, 2.2, 5.5), 1.0, scale=(3.0, 2.3, 2.8), jitter=0.05, subdiv=3, floor=0.0)
    for s in (-1, 1):
        jaw = [(s * 3.2, 0.7, 5.0), (s * 3.0, 0.6, 0.5), (s * 2.0, 0.5, -4.5), (s * 0.5, 0.45, -9.0)]
        bone.tube(jaw, [0.8, 0.65, 0.5, 0.35], segs=8)
        bone.ico((s * 2.6, 2.6, 4.2), 1.1, 2, scale=(0.7, 0.9, 1))
        dark.ico((s * 3.15, 2.7, 4.2), 0.75, 2, scale=(0.35, 0.8, 0.8))
        bone.tube([(s * 1.2, 2.6, 3.5), (s * 0.9, 2.0, -1.5), (s * 0.35, 1.3, -7.5)], [0.8, 0.55, 0.3], segs=8)
    for k in range(6):  # teeth / baleen stubs along the lower jaw
        for s in (-1, 1):
            z = 3.0 - k * 1.8
            x = s * (3.0 - 0.25 * k)
            bone.cyl((x, 0.9, z), (x * 0.95, 1.7, z), 0.18, 0.04, segs=5)


def ribcage():
    m = item("Ribcage", "Giant whale ribcage: a spine of vertebrae with ribs arching to the floor, about 36 long and 13 tall. Swim through it. Abyssal Trench.", True)
    bone = part(m, "Bone", "Bone")
    spine = []
    for k in range(15):
        z = -18 + k * 2.6
        y = 11.0 + 1.6 * math.sin(k / 14 * math.pi) - 0.0
        spine.append((0, y, z))
        bone.ico((0, y, z), 1.0, 1, scale=(1.1, 0.9, 0.7), jitter=0.05)
    bone.tube(spine, 0.55, segs=8)
    for k in range(2, 13, 1):
        sx, sy, sz = spine[k]
        span = 6.5 + 1.5 * math.sin(k / 14 * math.pi)
        for s in (-1, 1):
            pts = [(s * 0.6, sy, sz)]
            for t in (0.25, 0.5, 0.75, 1.0):
                a = t * math.pi * 0.62
                pts.append((s * span * math.sin(a) * 1.05, sy - (sy - 0.3) * (1 - math.cos(a)) ** 1.15 / (1 - math.cos(math.pi * 0.62)) ** 1.15, sz + 0.6 * t))
            bone.tube(pts, [0.45, 0.42, 0.38, 0.32, 0.26], segs=6)


def glow_stalk():
    m = item("GlowStalk", "Clump of bioluminescent stalks, 3-6 tall, each with a glowing bulb. Sways (Stalks, Bulbs).", False, sway=["Stalks", "Bulbs"])
    st = part(m, "Stalks", "Stalk")
    gl = part(m, "Bulbs", "Glow")
    for k in range(6):
        a, d = rng.uniform(0, TAU), rng.uniform(0, 1.0)
        x, z = math.cos(a) * d, math.sin(a) * d
        h = rng.uniform(3, 6)
        lean = rng.uniform(0, TAU)
        pts = [(x + math.cos(lean) * 0.6 * t * t, h * t, z + math.sin(lean) * 0.6 * t * t) for t in (0, 0.33, 0.66, 1.0)]
        st.tube(pts, [0.14, 0.12, 0.1, 0.08], segs=5)
        gl.ico(pts[-1], rng.uniform(0.3, 0.45), 2, scale=(1, 1.2, 1))


def lollipop():
    m = item("Lollipop", "Giant swirl lollipop stuck in the sand, about 8 tall. Candy Lagoon.", True)
    stick = part(m, "Stick", "CandyStripe")
    candy = part(m, "Candy", "Candy")
    stripe = part(m, "Swirl", "CandyStripe")
    stick.cyl((0, 0, 0), (0, 5.4, 0), 0.22, 0.22, segs=8)
    c = Vector((0, 6.4, 0))
    candy.cyl(tuple(c - Vector((0, 0, 0.35))), tuple(c + Vector((0, 0, 0.35))), 2.0, 2.0, segs=24)
    for s in (-1, 1):
        sp = []
        for i in range(60):
            t = i / 59
            a = t * TAU * 3 + (0 if s > 0 else math.pi)
            r = 0.15 + 1.75 * t
            sp.append((math.cos(a) * r, c.y + math.sin(a) * r, s * 0.36))
        stripe.tube(sp, [0.08 + 0.12 * (i / 59) for i in range(60)], segs=5)


def glitch_cubes():
    m = item("GlitchCubes", "Glitched cube stack, about 6 tall: cubes knocked out of line with thin glowing slices and a few "
             "loose pixels hovering above. Glitch Fields / The Void.", True)
    cubes = part(m, "Cubes", "Coral")
    dark = part(m, "Dark", "CoralDeep")
    glow = part(m, "Slices", "CoralTip")
    y = 0.0
    for k in range(5):
        s_ = 2.4 - 0.35 * k
        ox, oz = rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5)
        (cubes if k % 2 == 0 else dark).cbox(ox, y, oz, s_, s_ * 0.8, s_, cut=0.04, bevel=0.0, rot=rng.uniform(-0.3, 0.3))
        glow.cbox(ox + rng.uniform(-0.3, 0.3), y + s_ * 0.8, oz, s_ * 1.15, 0.1, s_ * 0.5, cut=0.02, bevel=0.0, rot=rng.uniform(-0.6, 0.6))
        y += s_ * 0.8 + 0.12
    for _ in range(9):
        a, d = rng.uniform(0, TAU), rng.uniform(0.5, 2.2)
        sz = rng.uniform(0.25, 0.55)
        (glow if rng.random() < 0.4 else cubes).cbox(math.cos(a) * d, y + rng.uniform(0.3, 2.0), math.sin(a) * d, sz, sz, sz, cut=0.02, bevel=0.0)
    for _ in range(5):
        a, d = rng.uniform(0, TAU), rng.uniform(1.8, 3.0)
        sz = rng.uniform(0.5, 1.0)
        dark.cbox(math.cos(a) * d, 0, math.sin(a) * d, sz, sz, sz, cut=0.03, bevel=0.0, rot=rng.uniform(0, 1))


# ---------------------------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------------------------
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
        parts = {}
        for p in model.parts:
            obj = p.finish(empty)
            parts[p.suffix] = {"color": list(p.color), "material": p.material, "transparency": p.transparency,
                               "collide": False, "role": info["roles"][p.suffix],
                               "tris": sum(len(poly.vertices) - 2 for poly in obj.data.polygons)}
        manifest["models"][model.name] = {"bboxMin": [round(v, 4) for v in mins], "bboxMax": [round(v, 4) for v in maxs], "parts": parts}
        info["bboxMin"], info["bboxMax"], info["parts"], info["empty"] = mins, maxs, parts, empty
        empty.location = bm.R2B(layout_x - mins[0], 0, -400)
        layout_x += maxs[0] - mins[0] + 4
        print("ITEM", model.name, "size", [round(maxs[a] - mins[a], 2) for a in range(3)],
              "tris", sum(v["tris"] for v in parts.values()), "maxpart", max(v["tris"] for v in parts.values()))
    models_dir = os.path.join(ROOT, "models")
    with open(os.path.join(models_dir, "ReefKit_manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    glb = os.path.join(models_dir, "ReefKit.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_yup=True, export_apply=True, use_selection=False)
    print("EXPORTED", glb)
    write_import(manifest)
    write_luau()


def write_import(manifest):
    """Studio import script (run with execute_luau in Edit after inserting the uploaded asset as
    ServerStorage.ReefKitImport): rebuilds clean templates into ServerStorage.ReefKit."""
    rows = []
    for name, mi in manifest["models"].items():
        ps = ",".join(f'["{s}"]={{c={{{d["color"][0]},{d["color"][1]},{d["color"][2]}}},m="{d["material"]}",t={d["transparency"]}}}'
                      for s, d in mi["parts"].items())
        mn, mx = mi["bboxMin"], mi["bboxMax"]
        rows.append(f"  {name}={{min={{{mn[0]},{mn[1]},{mn[2]}}},max={{{mx[0]},{mx[1]},{mx[2]}}},parts={{{ps}}}}},")
    body = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reef_import_body.luau")).read()
    with open(os.path.join(ROOT, "models", "ReefKit_import.luau"), "w", newline="\n") as fh:
        fh.write("-- Written by assets/blender/make_reefs.py. Set ASSET below to the uploaded model's id first.\n")
        fh.write("local MANIFEST = {\n" + "\n".join(rows) + "\n}\n" + body)


def lua_val(v, ind=1):
    pad = "\t" * ind
    if isinstance(v, dict):
        if not v:
            return "{}"
        keys = list(v.keys())
        def key(k):
            return k if k.isidentifier() else f'["{k}"]'
        return "{\n" + ",\n".join(f"{pad}\t{key(k)} = {lua_val(v[k], ind + 1)}" for k in keys) + ",\n" + pad + "}"
    if isinstance(v, (list, tuple)):
        if not v:
            return "{}"
        if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
            return "{ " + ", ".join(f"{x:g}" for x in v) + " }"
        return "{ " + ", ".join(lua_val(x, ind) for x in v) + " }"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return json.dumps(v)
    return f"{v:g}"


def write_luau():
    models = {}
    for model, info in ITEMS:
        mn, mx = info["bboxMin"], info["bboxMax"]
        e = {"model": model.name, "note": info["note"], "size": [round(mx[a] - mn[a], 2) for a in range(3)],
             "parts": info["roles"], "tall": info["tall"]}
        if info["sway"]:
            e["sway"] = info["sway"]
        if "tile" in info:
            e["tile"] = info["tile"]
        models[info["id"]] = e
    pals = {}
    for name, p in PALETTES.items():
        d = {k: list(v) for k, v in p.items() if k != "neon"}
        if p["neon"]:
            d["neon"] = p["neon"]
        pals[name] = d
    L = [
        "-- Written by assets/blender/make_reefs.py: don't edit by hand, re-run the script.",
        "-- Living reefs kit: semi-realistic Blender coral reef pieces + a sea floor tile (assets/models/ReefKit.glb).",
        "-- In the place: templates are ServerStorage.ReefKit.<model> (pivot = bottom centre, nothing collides).",
        "-- Models: name -> { model, note, size (studs), parts = part name -> colour role, tall (keep away from",
        "--   nests and runs), sway = parts that sway (moving life, later step), tile = floor tile size }.",
        "-- Palettes: set name -> role -> { r, g, b } (+ neon = roles drawn as Neon). The templates carry ShallowPink.",
        "-- Zones: Config.Biomes name -> the palette sets that zone picks from (same meshes, recoloured).",
        "return {",
        f"\tModels = {lua_val(models, 1)},",
        f"\tPalettes = {lua_val(pals, 1)},",
        f"\tZones = {lua_val(ZONES, 1)},",
        "}",
    ]
    path = os.path.join(PROJECT, "src", "shared", "ReefModels.luau")
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    print("WROTE", path)


# ---------------------------------------------------------------------------------------------
# previews
# ---------------------------------------------------------------------------------------------
_pmats = {}


def pmat(color):
    key = tuple(color)
    if key not in _pmats:
        m = bpy.data.materials.new("P_%d_%d_%d" % key)
        m.diffuse_color = (bm.srgb_to_lin(key[0]), bm.srgb_to_lin(key[1]), bm.srgb_to_lin(key[2]), 1)
        _pmats[key] = m
    return _pmats[key]


def place(name, x, y, z, yaw_deg=0.0, scale=1.0, palette="ShallowPink"):
    info = next(i for m, i in ITEMS if i["id"] == name)
    e = bpy.data.objects.new(f"P_{name}_{x:.1f}_{z:.1f}", None)
    bpy.context.scene.collection.objects.link(e)
    pl = PALETTES[palette]
    for ch in info["empty"].children:
        c = ch.copy()
        c.data = ch.data.copy()
        suffix = ch.name.split("__", 1)[1]
        c.data.materials.clear()
        c.data.materials.append(pmat(pl[info["roles"][suffix]]))
        bpy.context.scene.collection.objects.link(c)
        c.parent = e
        c.location = (0, 0, 0)
        c.hide_render = False
    e.location = bm.R2B(x, y, z)
    e.rotation_euler = (0, 0, math.radians(-yaw_deg))
    e.scale = (scale, scale, scale)
    return e


def shoot(cam, cam_data, frm, to, lens, path, w=1800, h=1000):
    sc = bpy.context.scene
    target = bm.R2B(*to)
    cam.location = bm.R2B(*frm)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def render_previews():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    try:
        sc.view_settings.view_transform = "Standard"
    except Exception:
        pass
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = "STUDIO", "MATERIAL", True, True
    world = bpy.data.worlds.new("Sea")
    world.color = (bm.srgb_to_lin(70), bm.srgb_to_lin(170), bm.srgb_to_lin(180))
    sc.world = world
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.clip_end = 2000
    cam = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    for _, info in ITEMS:
        for ch in info["empty"].children:
            ch.hide_render = True
    previews = os.path.join(ROOT, "previews")
    # 1. the sheet: rows on floor tiles. Row A = ShallowPink, row B = ShallowOrange (every piece),
    #    row C = coral family recoloured for the later zones.
    pieces = ["BrainCoral", "FanCoral", "BranchCoral", "TubeCoral", "Anemone", "SeaGrass", "Starfish", "Clam", "RockCluster", "RockSpire"]
    for tx in range(-1, 2):
        for tz in range(0, 2):
            place("Floor", tx * TILE, 0, -tz * TILE)
    for row, palette in ((0, "ShallowPink"), (1, "ShallowOrange")):
        x = -36.0
        for name in pieces:
            info = next(i for m, i in ITEMS if i["id"] == name)
            w = info["bboxMax"][0] - info["bboxMin"][0]
            place(name, x + w / 2, 0, -8 - row * 14, 0, 1.0, palette)
            x += w + 2.5
    x = -50.0
    for palette in ("KelpGreen", "KingdomViolet", "KingdomCyan", "WreckRed", "VentEmber", "CrystalTeal", "AbyssGlow"):
        for name, dx in (("BrainCoral", 0), ("FanCoral", 4.5), ("BranchCoral", 10.5)):
            place(name, x + dx, 0, -40, 0, 0.8, palette)
        x += 15.5
    shoot(cam, cam_data, (0, 52, 50), (0, 0, -24), 28, os.path.join(previews, "ReefKit.png"), 2000, 1200)
    # 2. a small reef scene on its own tiles (far away from the sheet)
    for o in list(bpy.data.objects):
        if o.name.startswith("P_"):
            o.hide_render = True
            for ch in o.children:
                ch.hide_render = True
    OX = 400
    for tx in range(-1, 2):
        for tz in range(-1, 2):
            place("Floor", OX + tx * TILE, 0, tz * TILE)
    S = random.Random(5)
    place("RockSpire", OX - 14, 0, -10, 20, 1.6)
    place("RockCluster", OX + 4, 0, -16, 60, 1.4, "ShallowOrange")
    place("FanCoral", OX - 6, 0, -18, 10, 1.3)
    place("FanCoral", OX + 14, 0, -20, -25, 1.0, "ShallowOrange")
    place("BranchCoral", OX - 20, 0, -3, 0, 1.2, "ShallowOrange")
    place("BranchCoral", OX + 12, 0, -9, 40, 0.9)
    place("TubeCoral", OX - 9, 0, -6, 0, 1.1, "ShallowOrange")
    place("TubeCoral", OX + 20, 0, -12, 0, 0.9)
    place("BrainCoral", OX - 2, 0, -6, 0, 1.3)
    place("BrainCoral", OX + 8, 0, -2, 0, 0.8, "ShallowOrange")
    place("Anemone", OX + 2, 0, 2, 0, 1.0)
    place("Anemone", OX - 13, 0, 3, 0, 0.8, "ShallowOrange")
    place("Clam", OX + 6, 0, 6, -30, 1.2)
    for k in range(6):
        place("SeaGrass", OX + S.uniform(-24, 24), 0, S.uniform(-22, 4), S.uniform(0, 360), S.uniform(0.8, 1.2))
    for k in range(4):
        place("Starfish", OX + S.uniform(-15, 15), 0, S.uniform(0, 12), S.uniform(0, 360), S.uniform(0.7, 1.1), S.choice(["ShallowPink", "ShallowOrange"]))
    shoot(cam, cam_data, (OX + 6, 13, 30), (OX, 2.5, -8), 28, os.path.join(previews, "ReefKit_Scene.png"), 1800, 1000)
    # 3. the zone pieces, each in its zone's colours, on that zone's floor
    for o in list(bpy.data.objects):
        if o.name.startswith("P_"):
            o.hide_render = True
            for ch in o.children:
                ch.hide_render = True
    ZX = 1000
    rows = [
        ("KelpGreen", ["KelpTall", "RockCluster", "SeaGrass", "BranchCoral", "KelpTall"]),
        ("KingdomViolet", ["CoralSpire", "CoralArch", "Clam", "FanCoral", "CoralSpire"]),
        ("WreckRed", ["Shipwreck", "Barrel", "Crate", "Cannon", "Anchor", "Treasure"]),
        ("VentEmber", ["VentChimney", "BasaltColumns", "LavaCrack", "TubeCoral", "VentChimney"]),
        ("CrystalTeal", ["CrystalCluster", "Stalagmite", "GlowMushroom", "CrystalCluster", "Anemone"]),
        ("AbyssGlow", ["Ribcage", "WhaleSkull", "GlowStalk", "Anemone", "CrystalCluster"]),
        ("CandyPink", ["Lollipop", "KelpTall", "BrainCoral", "BranchCoral", "Lollipop"]),
        ("GlitchNeon", ["GlitchCubes", "CrystalCluster", "GlitchCubes", "BasaltColumns", "GlowStalk"]),
    ]
    for r, (palette, names) in enumerate(rows):
        z0 = -r * 60
        for tx in range(-1, 3):
            place("Floor", ZX + tx * TILE, 0, z0, 0, 1.0, palette)
        x = ZX - 40
        for name in names:
            info = next(i for m, i in ITEMS if i["id"] == name)
            w = info["bboxMax"][0] - info["bboxMin"][0]
            place(name, x + w / 2, 0, z0, 0, 1.0, palette)
            x += w + 4
        info0 = x
        mid = (ZX - 40 + info0) / 2
        shoot(cam, cam_data, (mid, 16, z0 + 44), (mid, 4, z0), 24, os.path.join(previews, f"_zone_row{r}.png"), 1000, 520)
    print("PREVIEWS done")


def main():
    bm.clear_scene()
    brain_coral()
    fan_coral()
    branch_coral()
    tube_coral()
    anemone()
    sea_grass()
    starfish_item()
    clam()
    rock_cluster()
    rock_spire()
    floor_tile()
    for build in (kelp_tall, coral_spire, coral_arch, shipwreck, barrel, crate, cannon, anchor, treasure, vent_chimney,
                  basalt_columns, lava_crack, crystal_cluster, stalagmite, glow_mushroom, whale_skull, ribcage, glow_stalk, lollipop, glitch_cubes):
        build()
    export_and_write()
    render_previews()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "ReefKit.blend"))
    print("SAVED")


if __name__ == "__main__":
    main()
