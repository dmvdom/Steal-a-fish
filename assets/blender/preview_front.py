"""Front close-up render of a saved model: blender -b <file.blend> -P preview_front.py -- <out.png> [targetZ] [distance]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sflib as L

args = sys.argv[sys.argv.index("--") + 1:]
out = args[0]
tz = float(args[1]) if len(args) > 1 else 1.8
dist = float(args[2]) if len(args) > 2 else 6
L.render_preview(out, target=(0, 0, tz), distance=dist, height=0.6, angle_deg=0)
