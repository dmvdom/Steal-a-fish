"""Fish made by hand from nothing (there is no shape file for them)."""


def cube_puffer(g):
    # a cube of a fish: body, little fins, tail, stubby spikes on the corners
    g.box((-0.62, -0.62, -0.62), (0.62, 0.62, 0.62), "Head", "FFD84A")
    x, y, z = g.centres()
    body = g.id > 0
    g.fill(body & (z < -0.2), col="FFF3C4")
    g.fill(body & (y > 0.2), "Head")
    g.fill(body & (y <= 0.2), "Spine1_0")
    for a in (-0.62, 0.62):
        for b in (-0.62, 0.62):
            for c in (-0.62, 0.62):
                g.ball((a, b * 0.98, c), 0.12, "Head_horn" if b > 0 else "Spine1_0_tip", "F08A2C")
    g.sheet([(-0.6, 0.1), (-1.05, 0.5), (-1.15, 0.0), (-1.05, -0.5), (-0.6, -0.1)], 0, "Spine1_1_fin", "F08A2C", thick=3)
    g.sheet([(0.25, 0.6), (-0.1, 1.0), (-0.45, 0.95), (-0.35, 0.6)], 0, "Spine1_0_fin", "F08A2C", thick=3)
    g.tube([(0.6, -0.05, -0.15), (0.95, -0.3, -0.05)], [0.16, 0.2], "Fin_pectoral_L", "F08A2C", flat=(1, 1, 2.5))
    g.box((-0.14, 0.6, -0.3), (0.14, 0.72, -0.18), "Head_lips", "E0609A")
    g.mirror()


TWEAKS = {}  # Cube Puffer itself is in odd_dream_a.py; this small one stays as an example for the guide
