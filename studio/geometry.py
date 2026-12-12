"""Geometry and materials shared between the set and the tabby rig."""

from math import tau
import bpy
import numpy as np
from mathutils import Vector as V


def rgb(h):
    if not isinstance(h, str):
        return h
    return tuple(
        pow((int(h[i : i + 2], 16) / 255 + 0.055) / 1.055, 2.4) for i in (0, 2, 4)
    )


def col(h):
    return (*rgb(h), 1.0)


def mat(name, h, rough=0.6, metal=0, glow=0, fuzz=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes.get("Principled BSDF")
    n.inputs["Base Color"].default_value = col(h)
    n.inputs["Roughness"].default_value = rough
    n.inputs["Metallic"].default_value = metal
    if glow:
        n.inputs["Emission Color"].default_value = col(h)
        n.inputs["Emission Strength"].default_value = glow
    if fuzz:
        n.inputs["Sheen Weight"].default_value = fuzz
        n.inputs["Sheen Roughness"].default_value = 0.5
        n.inputs["Specular IOR Level"].default_value = 0.22
    return m


def vmat(name, fuzz=0.21, rough=0.76):
    m = mat(name, "FFFFFF", rough, fuzz=fuzz)
    tree = m.node_tree
    n = tree.nodes.new("ShaderNodeVertexColor")
    n.layer_name = "Tint"
    tree.links.new(
        n.outputs["Color"], tree.nodes.get("Principled BSDF").inputs["Base Color"]
    )
    return m


def add(name, data, par=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    o.parent = par
    o.location = loc
    return o


def group(name, par=None, loc=(0, 0, 0)):
    return add(name, None, par, loc)


def mobj(name, v, f, m, par=None, tint=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.update()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    if m:
        me.materials.append(m)
    if tint is not None:
        data = me.color_attributes.new(name="Tint", type="FLOAT_COLOR", domain="POINT")
        rgba = np.ones((len(v), 4), dtype=np.float32)
        rgba[:, :3] = np.array(tint).reshape(-1, 3)
        data.data.foreach_set("color", rgba.ravel())
    return add(name, me, par)


def meshset(o, vs):
    o.data.vertices.foreach_set(
        "co", np.ascontiguousarray(vs, dtype=np.float32).ravel()
    )
    o.data.update()


def ell(name, par, loc, size, m, rot=(0, 0, 0), n=32):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=n, ring_count=int(n * 0.6), radius=1.0
    )
    o = bpy.context.object
    o.name = name
    o.parent = par
    o.location = loc
    o.scale = size
    o.rotation_euler = rot
    o.data.materials.append(m)
    o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), dtype=bool))
    return o


def grids(n, rows):
    return [
        (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
        for j in range(rows - 1)
        for i in range(n)
    ]


def sweep(points, width, n=12):
    pos = np.array(points, dtype=np.float32)
    d = np.gradient(pos, axis=0)

    def unit(v):
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1.0e-7)

    d = unit(d)
    ex = unit(np.cross([0.0, 1.0, 0.0], d))
    ey = np.cross(d, ex)
    a = np.arange(n) * tau / n
    return (
        pos[:, None, :]
        + np.array(width).reshape(-1, 1, 1)
        * (
            np.cos(a)[None, :, None] * ex[:, None, :]
            + np.sin(a)[None, :, None] * ey[:, None, :]
        )
    ).reshape(-1, 3)


def line(name, par, pts, r, m, n=12):
    return mobj(name, sweep(pts, r, n).tolist(), grids(n, len(pts)), m, par)


def bez(a, b, c, d, k):
    u = np.linspace(0, 1, k)[:, None]
    return (
        np.array(a) * (1 - u) ** 3
        + 3 * np.array(b) * u * (1 - u) ** 2
        + 3 * np.array(c) * (1 - u) * u**2
        + np.array(d) * u**3
    )


def roundedbox(name, loc, dims, m, r):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.data.materials.append(m)
    be = ob.modifiers.new("Radii", "BEVEL")
    be.width = r
    be.segments = 6
    ob.modifiers.new("Normals", "WEIGHTED_NORMAL")
    return ob


def light(name, loc, target, power, size, h, aspect=1):
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.shape = "RECTANGLE"
    lamp.size = size
    lamp.size_y = size * aspect
    lamp.energy = power
    lamp.color = rgb(h)
    o = add(name, lamp, None, loc)
    o.rotation_euler = (V(target) - o.location).to_track_quat("-Z", "Y").to_euler()
    return o
