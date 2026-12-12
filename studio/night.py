"""Rain at the midnight snack stall. All sets, signage and rain are geometric."""

from math import sin
from random import Random
import bpy
from .geometry import col, light, mat, roundedbox, group, ell
from .neon import tube, phosphor, fish


def halation(scene):
    tree = bpy.data.node_groups.new("Halation", "CompositorNodeTree")
    scene.compositing_node_group = tree
    tree.interface.new_socket(
        name="Image", in_out="OUTPUT", socket_type="NodeSocketColor"
    )
    render = tree.nodes.new("CompositorNodeRLayers")
    glow = tree.nodes.new("CompositorNodeGlare")
    for key, val in {
        "Type": "Fog Glow",
        "Quality": "High",
        "Threshold": 0.79,
        "Smoothness": 0.3,
        "Strength": 1.28,
        "Size": 0.50,
        "Saturation": 1.23,
    }.items():
        glow.inputs[key].default_value = val
    out = tree.nodes.new("NodeGroupOutput")
    tree.links.new(render.outputs["Image"], glow.inputs["Image"])
    tree.links.new(glow.outputs["Image"], out.inputs["Image"])


def setup():
    r = bpy.context.scene
    halation(r)
    r.view_settings.exposure = -0.34
    r.world.node_tree.nodes["Background"].inputs["Color"].default_value = col("38355f")
    r.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.27
    r.cycles.diffuse_bounces = 1
    r.cycles.glossy_bounces = 2
    r.cycles.sample_clamp_direct = 30.0
    rng = Random(901)
    dark = mat("Midnight brick", "101423", 0.66)
    metal = mat("Gunmetal", "192338", 0.27, 0.56)
    wet = mat("Rain on enamel", "142739", 0.26, 0.57)
    g = wet.node_tree
    noise = g.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 27.0
    noise.inputs["Detail"].default_value = 5
    bump = g.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.089
    bump.inputs["Distance"].default_value = 0.023
    g.links.new(noise.outputs[0], bump.inputs["Height"])
    g.links.new(bump.outputs[0], g.nodes["Principled BSDF"].inputs["Normal"])
    amber = phosphor("Lantern", "ffaa4e", 4.1)
    blue = phosphor("Porcelain", "2780fa", 2.42)
    teal = phosphor("Seoul", "01ddd9", 3.4)
    red = phosphor("Vermilion", "ff3d28", 3.7)
    violet = phosphor("Iris", "9936ff", 2.5)
    ivory = phosphor("Ice", "c9faff", 3)
    base = group("Rooftop")
    roundedbox("Wet counter", (0, -0.405, -0.128), (12.0, 5.96, 0.256), wet, 0.04)
    for y in (-3.28, 1.86):
        tube(base, [(-6, y, 0.003), (6, y, 0.003)], 0.011, teal)
    roundedbox("Across the way", (0, 10, 2), (26, 0.3, 20), dark, 0.02)
    roundedbox("Tiled road", (0, 4.4, -2.15), (21, 17, 0.23), wet, 0.06)
    # Abstract windows recede behind the noodle shop.
    distant = [
        phosphor("Window glass", c, power)
        for c, power in [
            ("4080b3", 0.64),
            ("675acb", 0.31),
            ("fb9950", 0.44),
            ("3c94ab", 0.53),
            ("e75689", 0.43),
        ]
    ]
    for i in range(9):
        x = i * 1.43 - 5.7
        z = rng.uniform(-1.7, -0.8)
        y = rng.uniform(6.54, 8.62)
        roundedbox("Cafe", (x, y, 3.1), (1.39, 0.87, 10.0), metal, 0.01)
        for k in range(9):
            tone = rng.choice(distant)
            for side in (-1, 1):
                if rng.random() < 0.5:
                    continue
                roundedbox(
                    "Apartment",
                    (x + 0.298 * side, y - 0.45, z + k * 0.91),
                    (0.245, 0.022, 0.24),
                    tone,
                    0.011,
                )
    for j in range(3):
        side = 1 if j == 0 else -1
        x = side * (2.14 + j * 1.08)
        roundedbox("Gantry", (x, 3.8, 2.4), (1.03, 1.0, 9), metal, 0.03)
        tube(
            base,
            [(x - side * 0.49, 3.26, -1), (x - side * 0.49, 3.26, 6)],
            0.036,
            [teal, red, violet][j],
        )
    for wire in range(3):
        tube(
            base,
            [
                (-6, 4.1, 5.67 + wire * 0.21),
                (-0.11, 4.1, 4.11 + wire * 0.21),
                (6, 4.1, 5.29 + wire * 0.19),
            ],
            0.022,
            dark,
        )
    # Suspended fish shop sign. The fin and sign swing independently.
    board = group("Fishmonger", None, (-1.395, 3.2, 3.16))
    b = roundedbox("Backlit sign", (0, 0.065, 0), (1.54, 0.11, 0.825), metal, 0.072)
    b.parent = board
    trim = [
        (-0.65, 0.36),
        (0.65, 0.36),
        (0.72, 0.29),
        (0.72, -0.29),
        (0.65, -0.36),
        (-0.65, -0.36),
        (-0.72, -0.29),
        (-0.72, 0.29),
    ]
    tube(board, [(x, -0.003, z) for x, z in trim], 0.012, blue, loop=True, soft=False)
    sign, fin = fish(board, teal, ivory, 2.12)
    sign.location = (-0.055, -0.04, 0)
    for x in (-1.935, -0.855):
        tube(base, [(x, 3.23, 3.76), (x, 3.23, 7)], 0.022, metal)
    for i in range(12):
        x = -5 + i * 0.88
        z = 3.98 + 0.038 * x * x
        tube(base, [(x, 4.1, z + 0.22), (x, 4.1, z - 0.16)], 0.006, dark)
        ell("Filament", base, (x, 4.1, z - 0.17), (0.049, 0.049, 0.064), amber, n=16)
    # Hand-bent 24h tubing.
    mark = group("24h", None, (1.46, 2.88, 2.8))
    roundedbox("Panel", (1.46, 2.95, 2.8), (0.704, 0.12, 1.96), metal, 0.064)
    for pts, soft in [
        (
            [
                (-0.17, 0.695),
                (-0.13, 0.784),
                (0.11, 0.76),
                (0.151, 0.623),
                (-0.158, 0.352),
                (0.184, 0.337),
            ],
            True,
        ),
        ([(0.065, 0.213), (-0.173, -0.118), (0.183, -0.118)], False),
        ([(0.089, 0.134), (0.089, -0.24)], False),
        ([(-0.118, -0.352), (-0.118, -0.82)], False),
        ([(-0.118, -0.61), (0.051, -0.545), (0.131, -0.607), (0.131, -0.82)], True),
    ]:
        tube(mark, [(x, -0.017, z) for x, z in pts], 0.023, red, soft=soft)
    for i in range(62):
        size = rng.uniform(0.007, 0.048)
        ell(
            "City lights",
            base,
            (rng.uniform(-4.2, 4.2), rng.uniform(3.83, 5.53), rng.uniform(-1.7, 2.4)),
            (size, size, size),
            rng.choice([teal, amber, red, ivory]),
            n=10,
        )
    # Real droplets near the camera. A downpour outside the canopy.
    droplet = mat("Condensation", "8195bc", 0.098, 0.65)
    for i in range(180):
        x, y = rng.uniform(-3.2, 3.2), rng.uniform(-3.31, 1.25)
        size = 0.004 + 0.037 * rng.random() ** 3
        ell(
            "Water beads",
            base,
            (x, y, 0.002),
            (size, size * 0.86, size * 0.41),
            droplet,
            n=10,
        )
    spray = phosphor("Rain", "6675b2", 0.93)
    rain = []
    for i in range(123):
        h = rng.uniform(0.06, 0.22)
        ob = tube(
            None,
            [(-h * 0.126, 0, -h), (0, 0, 0)],
            rng.uniform(0.0022, 0.0048),
            spray,
            soft=False,
        )
        rain.append(
            (
                ob,
                rng.uniform(-4.2, 4.2),
                rng.uniform(0.94, 3.17),
                rng.random() * 6.8,
                rng.uniform(5.0, 7.4),
            )
        )
    light("Moon wash", (-2.86, -3.29, 5.0), (0, 0, 1.4), 144.0, 3.1, "83baff")
    light("Rose neon", (2.08, 0.48, 3.8), (0, 0, 1.7), 114.0, 0.903, "ff3681", 3.0)
    light("Arcade strip", (-2.83, 1.2, 3.3), (0, -0.4, 1.4), 179.0, 0.68, "05e3ff", 3.0)
    light("Awning", (1.66, -3.34, 2.8), (0, -0.8, 0.2), 94.0, 1.53, "ff925f", 0.23)
    light("Reflected pink", (0, -1.82, 1.74), (0, 0.2, 1.18), 21.0, 1.1, "ff2484", 0.21)

    def animate(t):
        for ob, x, y, z, speed in rain:
            h = (z - t * speed) % 6.8
            ob.location = (x + h * 0.126, y, h - 0.49)
        board.rotation_euler.z = 0.1 + 0.078 * sin(1.6 * t)
        fin.rotation_euler.y = 0.31 * sin(4.4 * t)

    return animate
