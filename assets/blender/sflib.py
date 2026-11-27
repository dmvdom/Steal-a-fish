"""Shared helpers for building Steal a Fish models in Blender (run headless with -b -P).

Conventions (so every model drops into the game the same way):
  * Blender Z is up, the creature faces +Y (its head/face points along +Y).
  * 1 Blender unit = 1 metre; models are roughly life-size for a toy (fit in-game anyway).
  * Every mesh object gets a unique, meaningful name. Parts that should move when the
    creature swims carry a custom property "sway"/"bend" (0..1) that is exported as
    glTF extras and also encoded in the object name suffix "__w<0-100>" so it survives
    the Roblox importer (which drops extras).
"""
import bpy
import bmesh
import math
import os
from mathutils import Vector, Matrix


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


_materials = {}


def mat(name, rgb, emission=0.0, roughness=0.55):
    """Principled material from sRGB 0-255 colour."""
    key = (name, rgb, emission)
    if key in _materials:
        return _materials[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    lin = tuple(srgb_to_linear(c / 255) for c in rgb) + (1.0,)
    bsdf.inputs["Base Color"].default_value = lin
    bsdf.inputs["Roughness"].default_value = roughness
    if emission > 0:
        bsdf.inputs["Emission Color"].default_value = lin
        bsdf.inputs["Emission Strength"].default_value = emission
    m.diffuse_color = lin  # workbench preview colour
    _materials[key] = m
    return m


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _finish(obj, name, material, smooth=True, weight=None):
    obj.name = name if weight is None else f"{name}__w{int(round(weight * 100))}"
    obj.data.name = obj.name
    if material is not None:
        obj.data.materials.clear()
        obj.data.materials.append(material)
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    if weight is not None:
        obj["sway"] = weight
    return obj


def from_bmesh(bm, name, material, smooth=True, weight=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return _finish(obj, name, material, smooth, weight)


def lathe(name, profile, material, segments=16, smooth=True, weight=None, location=(0, 0, 0), scale=(1, 1, 1)):
    """Surface of revolution around Z from a list of (radius, z) points (bottom to top)."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        ring = []
        for s in range(segments):
            a = 2 * math.pi * s / segments
            ring.append(bm.verts.new((math.cos(a) * r * scale[0] + location[0], math.sin(a) * r * scale[1] + location[1], z * scale[2] + location[2])))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for s in range(segments):
            a, b = rings[i][s], rings[i][(s + 1) % segments]
            c, d = rings[i + 1][(s + 1) % segments], rings[i + 1][s]
            bm.faces.new((a, b, c, d))
    # caps where the radius isn't ~0
    if profile[0][0] > 1e-3:
        bm.faces.new(list(reversed(rings[0])))
    if profile[-1][0] > 1e-3:
        bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return from_bmesh(bm, name, material, smooth, weight)


def ellipsoid(name, center, radii, material, segments=16, rings=10, smooth=True, weight=None, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1.0)
    m = Matrix.Translation(Vector(center)) @ (rot.to_4x4() if rot else Matrix.Identity(4)) @ Matrix.Diagonal((*radii, 1.0))
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return from_bmesh(bm, name, material, smooth, weight)


def box(name, center, size, material, rot=None, smooth=False, weight=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    m = Matrix.Translation(Vector(center)) @ (rot.to_4x4() if rot else Matrix.Identity(4)) @ Matrix.Diagonal((*size, 1.0))
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return from_bmesh(bm, name, material, smooth, weight)


def tube(name, p0, p1, r0, r1, material, segments=10, smooth=True, weight=None, flat=1.0):
    """Tapered tube from p0 (radius r0) to p1 (radius r1); `flat` squashes it vertically."""
    p0, p1 = Vector(p0), Vector(p1)
    axis = (p1 - p0)
    length = axis.length
    bm = bmesh.new()
    rings = []
    for t, r in ((0.0, r0), (1.0, r1)):
        ring = []
        for s in range(segments):
            a = 2 * math.pi * s / segments
            ring.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r * flat, t * length)))
        rings.append(ring)
    for s in range(segments):
        a, b = rings[0][s], rings[0][(s + 1) % segments]
        c, d = rings[1][(s + 1) % segments], rings[1][s]
        bm.faces.new((a, b, c, d))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[1])
    # rotate +Z onto the axis, keeping the squash axis as close to world Z as possible
    zdir = axis.normalized()
    up = Vector((0, 0, 1)) if abs(zdir.z) < 0.95 else Vector((0, 1, 0))
    xdir = up.cross(zdir).normalized()
    ydir = zdir.cross(xdir)
    rot = Matrix((xdir, ydir, zdir)).transposed().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(p0) @ rot, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return from_bmesh(bm, name, material, smooth, weight)


def chain(prefix, points, radii, material, segments=10, flat=1.0, weights=None, smooth=True):
    """A continuous tapered limb through `points`, split into one object per span so each
    span can be animated separately. Neighbouring spans share their joint ring exactly,
    so there are no seams. Returns the list of objects."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    frames = []
    for i in range(n):
        if i == 0:
            d = pts[1] - pts[0]
        elif i == n - 1:
            d = pts[-1] - pts[-2]
        else:
            d = (pts[i + 1] - pts[i - 1])
        z = d.normalized()
        up = Vector((0, 0, 1)) if abs(z.z) < 0.95 else Vector((0, 1, 0))
        x = up.cross(z).normalized()
        y = z.cross(x)
        frames.append((x, y))
    rings = []
    for i in range(n):
        x, y = frames[i]
        ring = []
        for s in range(segments):
            a = 2 * math.pi * s / segments
            ring.append(pts[i] + x * math.cos(a) * radii[i] + y * math.sin(a) * radii[i] * flat)
        rings.append(ring)
    objs = []
    for i in range(n - 1):
        bm = bmesh.new()
        r0 = [bm.verts.new(v) for v in rings[i]]
        r1 = [bm.verts.new(v) for v in rings[i + 1]]
        for s in range(segments):
            bm.faces.new((r0[s], r0[(s + 1) % segments], r1[(s + 1) % segments], r1[s]))
        if i == 0:
            bm.faces.new(list(reversed(r0)))
        if i == n - 2:
            tip = bm.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * radii[-1])
            for s in range(segments):
                bm.faces.new((r1[s], r1[(s + 1) % segments], tip))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        w = weights[i] if weights else None
        objs.append(from_bmesh(bm, f"{prefix}_{i}", material, smooth, w))
    return objs


def plate(name, points, thickness, material, smooth=False, weight=None):
    """Flat polygon (list of 3D points, roughly planar) extruded to a thin plate."""
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in points]
    f = bm.faces.new(vs)
    bmesh.ops.recalc_face_normals(bm, faces=[f])
    n = f.normal.copy()
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    moved = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=n * thickness, verts=moved)
    bmesh.ops.translate(bm, vec=-n * thickness / 2, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return from_bmesh(bm, name, material, smooth, weight)


def triangle_count():
    total = 0
    per = {}
    dg = bpy.context.evaluated_depsgraph_get()
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            me = o.evaluated_get(dg).to_mesh()
            n = sum(len(p.vertices) - 2 for p in me.polygons)
            per[o.name] = n
            total += n
    return total, per


def export(path_glb, path_blend=None):
    os.makedirs(os.path.dirname(path_glb), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path_glb, export_format="GLB", export_extras=True, export_apply=True, export_cameras=False, export_lights=False, use_selection=False)
    if path_blend:
        bpy.ops.wm.save_as_mainfile(filepath=path_blend)


def render_preview(path_png, target=(0, 0, 1.5), distance=11, height=3.5, angle_deg=-30, res=720):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_shadows = True
    shading.show_cavity = True
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.film_transparent = False
    world = bpy.data.worlds.new("W")
    scene.world = world
    world.color = (0.35, 0.6, 0.85)
    cam_data = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    a = math.radians(angle_deg)
    t = Vector(target)
    cam.location = t + Vector((math.sin(a) * distance, math.cos(a) * distance, height))
    cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.filepath = path_png
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
