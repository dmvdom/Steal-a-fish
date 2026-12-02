"""Reusable stylized fish generator for Steal a Fish (used by batch scripts like fish_batch1.py).

A fish is lofted from cross-section ellipses along its length (tail at -Y, nose at +Y, Z up)
and split into a static Head plus a spine of segments that share their joint rings:
  Head (front), Spine1_0, Spine1_1, Spine1_2 (peduncle), Spine1_3 (tail fin)
Every object is named  "<Fish>--<Piece>__c<RRGGBB>[__n]"  so the game can split a batch GLB
into one template per fish, colour each piece (the importer drops materials) and animate it.
"""
import math
import bmesh
import bpy
from mathutils import Vector, Matrix, Euler

import sflib as L

TAU = 2 * math.pi


def hexc(rgb):
    return "%02X%02X%02X" % tuple(int(c) for c in rgb)


class Fish:
    """Collects the pieces of one fish, offset along X so a batch doesn't overlap."""

    def __init__(self, name, offset_x):
        self.name = name
        self.ox = offset_x
        self.pending = {}  # object name -> list of objects to join

    def add(self, piece, obj, rgb, neon=False, glass=False):
        nm = f"{self.name}--{piece}__c{hexc(rgb)}" + ("__n" if neon else "") + ("__g" if glass else "")
        obj.location.x += self.ox
        self.pending.setdefault(nm, []).append(obj)
        return obj

    def finish(self):
        """Joins pieces that share a name into single objects (fewer MeshParts in game)."""
        for nm, objs in self.pending.items():
            if len(objs) > 1:
                bpy.ops.object.select_all(action="DESELECT")
                for o in objs:
                    o.select_set(True)
                bpy.context.view_layer.objects.active = objs[0]
                bpy.ops.object.join()
            o = objs[0]
            o.name = nm
            o.data.name = nm
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bpy.ops.object.select_all(action="DESELECT")


GREY = L.mat("Preview", (200, 200, 200))
_matcache = {}


def m(rgb, neon=False):
    key = (tuple(rgb), neon)
    if key not in _matcache:
        _matcache[key] = L.mat("C" + hexc(rgb) + ("N" if neon else ""), tuple(int(c) for c in rgb), emission=2.0 if neon else 0.0)
    return _matcache[key]


# ---------------------------------------------------------------------------
# Body profile: control points (t, half-height, half-width, centre-z), t=0 tail .. 1 nose
# ---------------------------------------------------------------------------
def catmull(pts, t):
    ts = [p[0] for p in pts]
    if t <= ts[0]:
        return pts[0][1:]
    if t >= ts[-1]:
        return pts[-1][1:]
    for i in range(len(pts) - 1):
        if ts[i] <= t <= ts[i + 1]:
            p0 = pts[max(i - 1, 0)]
            p1, p2 = pts[i], pts[i + 1]
            p3 = pts[min(i + 2, len(pts) - 1)]
            u = (t - p1[0]) / (p2[0] - p1[0])
            out = []
            for k in range(1, 4):
                a, b, c, d = p0[k], p1[k], p2[k], p3[k]
                out.append(0.5 * ((2 * b) + (-a + c) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (-a + 3 * b - 3 * c + d) * u * u * u))
            return tuple(out)


DEFAULT_SPLITS = [1.0, 0.58, 0.38, 0.2, 0.0]


class Body:
    """`splits` are the piece boundaries from nose to tail: Head, then one spine segment per
    gap. `spine` names the limb ("Spine1" swishes sideways, "SpineV1" undulates up/down)."""

    def __init__(self, length, profile, splits=None, spine="Spine1"):
        self.L = length
        self.prof = profile
        self.splits = splits or DEFAULT_SPLITS
        self.spine = spine

    def spans(self):
        out = [("Head", self.splits[1], self.splits[0])]
        for k in range(len(self.splits) - 2):
            out.append((f"{self.spine}_{k}", self.splits[k + 2], self.splits[k + 1]))
        return out

    def tail_piece(self):
        return f"{self.spine}_{len(self.splits) - 2}"

    def y(self, t):
        return -self.L / 2 + t * self.L

    def at(self, t):
        hh, hw, zc = catmull(self.prof, t)
        return max(hh, 0.004), max(hw, 0.004), zc

    def point(self, t, a, grow=1.0):
        hh, hw, zc = self.at(t)
        return Vector((math.cos(a) * hw * grow, self.y(t), zc + math.sin(a) * hh * grow))

    def top(self, t):
        hh, hw, zc = self.at(t)
        return zc + hh

    def bottom(self, t):
        hh, hw, zc = self.at(t)
        return zc - hh

    def loft(self, t0, t1, a0=0.0, a1=TAU, n=8, segs=18, grow=1.0, cap0=False, cap1=False):
        """Surface between t0 and t1 (and angles a0..a1); returns a mesh object."""
        full = abs((a1 - a0) - TAU) < 1e-6
        cols = segs if full else segs + 1
        bm = bmesh.new()
        rings = []
        for i in range(n + 1):
            t = t0 + (t1 - t0) * i / n
            ring = []
            for s in range(cols):
                a = a0 + (a1 - a0) * s / segs
                ring.append(bm.verts.new(self.point(t, a, grow)))
            rings.append(ring)
        for i in range(n):
            for s in range(segs):
                s2 = (s + 1) % cols if full else s + 1
                bm.faces.new((rings[i][s], rings[i][s2], rings[i + 1][s2], rings[i + 1][s]))
        if full and cap0:
            c = bm.verts.new(Vector((0, self.y(t0), self.at(t0)[2])))
            for s in range(segs):
                bm.faces.new((rings[0][(s + 1) % cols], rings[0][s], c))
        if full and cap1:
            c = bm.verts.new(Vector((0, self.y(t1) + 0.002, self.at(t1)[2])))
            for s in range(segs):
                bm.faces.new((rings[-1][s], rings[-1][(s + 1) % cols], c))
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return L.from_bmesh(bm, "tmp", GREY, True)


# ---------------------------------------------------------------------------
# Fins and features
# ---------------------------------------------------------------------------
def fin_plate(points_yz, x=0.0, thick=0.035, smooth=False):
    """Flat fin in the YZ plane (points are (y, z))."""
    return L.plate("tmp", [(x, y, z) for (y, z) in points_yz], thick, GREY, smooth=smooth)


def side_fin(base, length, width, yaw, pitch, side, thick=0.03):
    """A pectoral/pelvic fin: a rounded paddle sticking out from `base` on one side."""
    pts = []
    for k in range(9):
        a = math.pi * k / 8
        pts.append((math.sin(a) * length, 0, math.cos(a) * width * 0.5 - width * 0.1))
    obj = L.plate("tmp", [(p[0], p[1], p[2]) for p in pts], thick, GREY)
    rot = Euler((pitch, 0, yaw * side)).to_matrix().to_4x4()
    if side < 0:
        obj.data.transform(Matrix.Scale(-1, 4, (1, 0, 0)))
        obj.data.flip_normals()
    obj.data.transform(rot)
    obj.location = base
    return obj


def eyes(f, body, t, size, zfrac=0.3, white=(250, 250, 250), pupil=(20, 20, 25), pupil_frac=0.62):
    hh, hw, zc = body.at(t)
    for side in (1, -1):
        pos = Vector((side * hw * 0.82, body.y(t), zc + hh * zfrac))
        out = Vector((side, 0.15, 0)).normalized()
        rot = out.to_track_quat("Z", "Y").to_matrix()
        f.add("Eye", L.ellipsoid("tmp", pos, (size, size, size * 0.55), GREY, segments=14, rings=8, rot=rot), white)
        f.add("Pupil", L.ellipsoid("tmp", pos + out * size * 0.42 + Vector((0, size * 0.12, 0)), (size * pupil_frac, size * pupil_frac, size * 0.3), GREY, segments=12, rings=6, rot=rot), pupil)
        f.add("Eye", L.ellipsoid("tmp", pos + out * size * 0.62 + Vector((0, size * 0.3, size * 0.25)), (size * 0.18, size * 0.18, size * 0.08), GREY, segments=8, rings=4, rot=rot), white)


SEG_T = [(0.0, 0.2), (0.2, 0.38), (0.38, 0.58)]  # Spine1_2, Spine1_1, Spine1_0
HEAD_T = (0.58, 1.0)


def seg_of(t, body=None):
    """Which piece a body position belongs to: 'Head' or '<spine>_k'."""
    if body is None:
        body = Body(1, [(0, 1, 1, 0), (1, 1, 1, 0)])
    for piece, a, b in body.spans():
        if a <= t <= b:
            return piece
    return body.spans()[-1][0]


def body_pieces(f, body, top_rgb, bottom_rgb=None, segs=18, glass=False):
    """Lofts the body into Head + spine segments; two-tone if bottom_rgb is given."""
    spans = []
    for piece, t0, t1 in body.spans():
        spans.append((piece, t0, t1, t0 <= 0.0001, t1 >= 0.9999))
    for piece, t0, t1, c0, c1 in spans:
        n = 10 if piece == "Head" else max(3, int(round((t1 - t0) * 28)))
        if bottom_rgb is None:
            f.add(piece, body.loft(t0, t1, n=n, segs=segs, cap0=c0, cap1=c1), top_rgb, glass=glass)
        else:
            f.add(piece, body.loft(t0, t1, 0, math.pi, n=n, segs=segs // 2), top_rgb)
            f.add(piece + "_belly", body.loft(t0, t1, math.pi, TAU, n=n, segs=segs // 2), bottom_rgb)
            if c0 or c1:
                # close the ends with small caps in the belly colour
                t = t0 if c0 else t1
                hh, hw, zc = body.at(t)
                f.add(piece + "_belly", L.ellipsoid("tmp", (0, body.y(t), zc), (hw, 0.01, hh), GREY, segments=12, rings=6), bottom_rgb)


def band(f, body, t0, t1, rgb, grow=1.03, a0=0.0, a1=TAU, segs=18):
    """A stripe / patch on the skin; belongs to whichever piece contains its middle."""
    piece = seg_of((t0 + t1) / 2, body)
    f.add(f"{piece}_band{int(t0 * 1000)}" if piece != "Head" else "HeadMark", body.loft(t0, t1, a0, a1, n=3, segs=segs, grow=grow), rgb)


def tail_fin(f, body, rgb, shape="fork", length=0.6, spread=0.55):
    """Caudal fin on Spine1_3, attached at the tail end of the body."""
    y0 = body.y(0.0) + 0.02
    zc = body.at(0.0)[2]
    if shape == "fork":
        pts = [(0, 0.06), (-length * 0.45, spread * 0.55), (-length, spread), (-length * 0.62, 0.0), (-length, -spread), (-length * 0.45, -spread * 0.55), (0, -0.06)]
    elif shape == "sickle":
        pts = [(0, 0.05), (-length * 0.5, spread * 0.6), (-length * 1.05, spread * 1.1), (-length * 0.55, 0.05), (-length * 0.55, -0.05), (-length * 1.05, -spread * 1.1), (-length * 0.5, -spread * 0.6), (0, -0.05)]
    elif shape == "fan":
        pts = [(0, 0.05)] + [(-length * (0.6 + 0.4 * math.cos(a)), spread * math.sin(a) * 1.05) for a in [math.radians(d) for d in range(80, -81, -20)]] + [(0, -0.05)]
    elif shape == "round":
        pts = [(0, 0.05)] + [(-length * (0.35 + 0.65 * math.cos(a)), spread * math.sin(a)) for a in [math.radians(d) for d in range(75, -76, -25)]] + [(0, -0.05)]
    elif shape == "shark":  # long upper lobe
        pts = [(0, 0.06), (-length * 0.45, spread * 0.7), (-length * 1.0, spread * 1.25), (-length * 0.55, 0.0), (-length * 0.6, -spread * 0.55), (-length * 0.3, -spread * 0.35), (0, -0.06)]
    elif shape == "fancy":
        pts = [(0, 0.06), (-length * 0.5, spread * 0.8), (-length * 1.1, spread * 1.05), (-length * 1.25, spread * 0.55), (-length * 0.8, 0.1), (-length * 1.25, -spread * 0.55), (-length * 1.1, -spread * 1.05), (-length * 0.5, -spread * 0.8), (0, -0.06)]
    else:
        raise ValueError(shape)
    obj = fin_plate([(y0 + y, zc + z) for (y, z) in pts], thick=0.04)
    f.add(body.tail_piece(), obj, rgb)
    return obj


def flukes(f, body, rgb, length=0.6, span=1.3):
    """Horizontal whale tail on the last spine piece."""
    y0 = body.y(0.0) + 0.03
    zc = body.at(0.0)[2]
    half = span / 2
    pts = [(0.05, 0), (half * 0.55, -length * 0.35), (half, -length * 0.9), (half * 0.6, -length * 0.95), (0.0, -length * 0.62), (-half * 0.6, -length * 0.95), (-half, -length * 0.9), (-half * 0.55, -length * 0.35), (-0.05, 0)]
    obj = L.plate("tmp", [(x, y0 + y, zc) for (x, y) in pts], 0.05, GREY)
    f.add(body.tail_piece(), obj, rgb)
    return obj


def dorsal_fin(f, body, rgb, t0, t1, height, shape="round", name=None):
    """Fin along the back between t0 and t1; it goes on the spine piece under its middle."""
    n = 6
    base = [(body.y(t0 + (t1 - t0) * i / n), body.top(t0 + (t1 - t0) * i / n) - 0.03) for i in range(n + 1)]
    outline = []
    for i in range(n, -1, -1):
        u = i / n
        y, z = base[i]
        if shape == "round":
            h = height * math.sin(math.pi * min(1, u * 1.1)) ** 0.7
        elif shape == "tall":  # triangular, peak near the front, swept back
            h = height * (u ** 0.6) * (1 - u) ** 0.15 if u < 0.98 else 0
        elif shape == "sail":
            h = height * (1 - abs(u - 0.7) / 0.7) ** 0.8
        else:
            h = height * 0.5
        outline.append((y - h * 0.35, z + h))
    pts = base + outline
    obj = fin_plate(pts, thick=0.035)
    f.add(name or (seg_of((t0 + t1) / 2, body) + "_dorsal"), obj, rgb)


def anal_fin(f, body, rgb, t0, t1, depth, shape="round"):
    n = 5
    base = [(body.y(t0 + (t1 - t0) * i / n), body.bottom(t0 + (t1 - t0) * i / n) + 0.03) for i in range(n + 1)]
    outline = []
    for i in range(n, -1, -1):
        u = i / n
        y, z = base[i]
        h = depth * (math.sin(math.pi * u) ** 0.7 if shape == "round" else (u ** 0.6 if u < 0.98 else 0))
        outline.append((y - h * 0.35, z - h))
    obj = fin_plate(base + outline, thick=0.035)
    f.add(seg_of((t0 + t1) / 2, body) + "_anal", obj, rgb)


def pectorals(f, body, rgb, t=0.66, length=0.3, width=0.2):
    hh, hw, zc = body.at(t)
    for side in (1, -1):
        base = Vector((side * hw * 0.9, body.y(t), zc - hh * 0.35))
        f.add("Fin_pectoral", side_fin(base, length, width, math.radians(-35), math.radians(-25), side), rgb)


def spikes(f, center, radius, rgb, count=40, length=0.12, rng=None, piece="Spikes"):
    """Little cones all over a sphere-ish body (pufferfish)."""
    import random
    rng = rng or random.Random(3)
    for i in range(count):
        # even-ish spread with a golden-angle spiral
        k = i + 0.5
        phi = math.acos(1 - 2 * k / count)
        theta = math.pi * (1 + 5 ** 0.5) * k
        d = Vector((math.cos(theta) * math.sin(phi), math.sin(theta) * math.sin(phi), math.cos(phi)))
        if d.y > 0.75:
            continue  # keep the face clear
        p = Vector(center) + Vector((d.x * radius[0], d.y * radius[1], d.z * radius[2]))
        f.add(piece, L.tube("tmp", p - d * 0.02, p + d * length, length * 0.32, 0.004, GREY, segments=6, smooth=False), rgb)
