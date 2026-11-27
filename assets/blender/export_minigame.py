"""Re-exports the mini-game props or emotes after you edit them in Blender.

    blender -b assets/blender/MiniGameProps.blend -P assets/blender/export_minigame.py
    blender -b assets/blender/MiniGameAnims.blend -P assets/blender/export_minigame.py

Or open the .blend, load this file in the Scripting tab and press Run. It writes
src/shared/BlenderProps.luau (any PROP_* empties) and/or src/shared/BlenderAnims.luau (the "R15"
armature). Clip ranges come from each root's "clips" property; move timeline keys freely inside them.
"""
import json
import os
import sys

import bpy

here = os.path.dirname(bpy.data.filepath) or os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import mglib as L

if any(o.name.startswith("PROP_") for o in bpy.data.objects):
    L.export_props(os.path.join(L.GAME, "src", "shared", "BlenderProps.luau"))
arm = bpy.data.objects.get("R15")
if arm is not None and arm.get("clips"):
    L.export_anims(arm, json.loads(arm["clips"]), os.path.join(L.GAME, "src", "shared", "BlenderAnims.luau"))
