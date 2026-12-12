"""Light through a casement, oak table, and procedural kitchen."""

import bpy
from mathutils import Vector as V
from .geometry import mat, add, col, light, roundedbox, rgb
from .room import kitchen


def windowlight():
    # Cast the broken reflection of the casement on the wood and plaster.
    target = V((-0.3, 0.15, 0.32))
    offset = V((-6.0, -1.55, 6.83))
    ld = bpy.data.lights.new("Afternoon sun", "SUN")
    ld.color = rgb("ffedc7")
    ld.energy = 1.47
    ld.angle = 0.118
    ob = add("Afternoon sun", ld, None, target + offset)
    ob.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()
    sh = mat("Light flag", "3a3131")
    for center, dims in [
        ((-3.28, 0.73, 3.38), (0.38, 13, 0.04)),
        ((-1.45, 0.73, 3.38), (0.134, 13, 0.04)),
        ((-5.59, 0.73, 3.38), (0.251, 13, 0.04)),
        ((-3.56, 0.496, 3.4), (8.0, 0.157, 0.028)),
        ((-3.56, -2.372, 3.4), (8.0, 0.27, 0.028)),
    ]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=center)
        o = bpy.context.object
        o.dimensions = dims
        o.rotation_euler.z = -0.272
        o.visible_camera = False
        o.visible_glossy = False
        o.visible_transmission = False
        o.visible_diffuse = False
        o.data.materials.append(sh)


def setup():
    kitchen()
    windowlight()
    wood = mat("Oiled maple", "c28e64", 0.39)
    tr = wood.node_tree

    def node(n):
        return tr.nodes.new("ShaderNode" + n)

    co = node("TexCoord")
    mp = node("Mapping")
    noise = node("TexNoise")
    ramp = node("ValToRGB")
    mp.inputs["Scale"].default_value = (0.8, 10.0, 14.0)
    noise.inputs["Scale"].default_value = 2.5
    noise.inputs["Roughness"].default_value = 0.54
    noise.inputs["Distortion"].default_value = 0.45
    noise.inputs["Detail"].default_value = 4.0
    cr = ramp.color_ramp
    cr.elements[0].position = 0.18
    cr.elements[0].color = col("aa5e3d")
    cr.elements[1].position = 0.83
    cr.elements[1].color = col("f5c281")
    cr.elements.new(0.44).color = col("d5925c")
    cr.elements.new(0.52).color = col("e5aa6a")
    for a, b in [
        (co.outputs["Object"], mp.inputs[0]),
        (mp.outputs[0], noise.inputs[0]),
        (noise.outputs[0], ramp.inputs[0]),
        (ramp.outputs[0], tr.nodes.get("Principled BSDF").inputs["Base Color"]),
    ]:
        tr.links.new(a, b)
    for k in range(5):
        roundedbox(
            "Maple board",
            (-2.71, 1.46 - k * 1.095, -0.165),
            (10.0, 1.094, 0.33),
            wood,
            0.023,
        )
    roundedbox(
        "Farm table apron",
        (-2.84, -0.6, -0.53),
        (9.88, 4.79, 0.58),
        mat("Apron", "84b7ad"),
        0.065,
    )
    for y in (-2.69, 1.53):
        roundedbox("Farm table legs", (1.93, y, -2), (0.33, 0.33, 3.8), wood, 0.06)
    light(
        "Window softbox", (-4.3, -3.4, 5.74), (0.0, 0.0, 1.0), 488, 3.95, "fff4e4", 1.2
    )
    light("Rim", (-2.4, 3.25, 5.8), (-0.4, -0.6, 1.5), 883, 2.95, "ffdfb4", 0.85)
    light("Cool fill", (4.9, -3.1, 4.0), (0, 0, 1.45), 145, 3.3, "cde3ff", 1.12)
    light("Long strip", (4.5, 0.65, 3.6), (1.0, -0.9, 0.6), 178, 0.73, "fcffff", 4.4)
    light("Sconce", (2.0, 1.8, 4.5), (2.0, 5.2, 1.6), 180, 4.0, "ffedce", 0.6)
