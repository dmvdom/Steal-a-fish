"""Checks voxfish's meshes: every face points outward (volume adds up) and the triangle winding matches the normals."""
import sys

import numpy as np

import voxfish as vf

for nm in sys.argv[1:]:
    g = vf.make(nm)
    for (piece, m), (q, n, c) in zip(vf.groups(g).items(), vf.fish_meshes(g).values()):
        w = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        bad = int((np.sum(w * n, 1) <= 0).sum())
        vol = np.sum(np.sum(q.mean(1) * n, 1) * np.linalg.norm(w, axis=1)) / 3 / g.h ** 3
        cells = int(m.sum())
        if bad or ("__t" not in piece and abs(vol - cells) > 0.5):
            print("WRONG", nm, piece, bad, round(vol, 1), cells)
    print("checked", nm, g.n, g.tris)
