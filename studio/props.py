"""Table props for the cat short. Coordinates are in scene units, with Z up."""

import math

import bpy
from mathutils import Vector


def _linear(hex_color):
    rgb = [int(hex_color[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(
        v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb
    ) + (1,)


def _material(name, color, roughness, metallic=0.0, coat=0.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = _linear(color)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    for key, value in (
        ("Base Color", mat.diffuse_color),
        ("Roughness", roughness),
        ("Metallic", metallic),
        ("Coat Weight", coat),
        ("Coat Roughness", 0.18),
    ):
        shader.inputs[key].default_value = value
    return mat


def _grain(mat, colors, scale, strength, distance):
    tree = mat.node_tree
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 2.8
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    for element, color, position in zip(ramp.color_ramp.elements, colors, (0.26, 0.74)):
        element.color = _linear(color)
        element.position = position
    shader = tree.nodes.get("Principled BSDF")
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    for output, input_ in (
        (noise.outputs["Fac"], ramp.inputs["Fac"]),
        (ramp.outputs["Color"], shader.inputs["Base Color"]),
        (noise.outputs["Fac"], bump.inputs["Height"]),
        (bump.outputs["Normal"], shader.inputs["Normal"]),
    ):
        tree.links.new(output, input_)


def _mesh(name, vertices, faces, mats, parent=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    for mat in mats:
        data.materials.append(mat)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    return obj


def _root(name, xy):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = (*xy, 0)
    return obj


def _lathe(name, profile, mats, parent, bands=None, segments=96):
    """A closed spun solid from an outer-to-inner or bottom-to-top profile."""
    angles = [math.tau * i / segments for i in range(segments)]
    vertices = [
        (r * math.cos(a), r * math.sin(a), z) for r, z in profile for a in angles
    ]
    faces = []
    for row in range(len(profile) - 1):
        for i in range(segments):
            j = (i + 1) % segments
            faces.append(
                (
                    row * segments + i,
                    row * segments + j,
                    (row + 1) * segments + j,
                    (row + 1) * segments + i,
                )
            )
    faces.extend(
        (
            tuple(reversed(range(segments))),
            tuple(range(len(vertices) - segments, len(vertices))),
        )
    )
    obj = _mesh(name, vertices, faces, mats, parent)
    for face in obj.data.polygons:
        row = face.index // segments
        face.use_smooth = face.index < len(faces) - 2
        if bands:
            face.material_index = bands.get(row, 0)
    return obj


def _ring(name, radius, z, wire, mat, parent):
    # A tiny flat seam on the inner surface closes the turned strip.
    profile = [
        (radius + wire * math.cos(a), z + wire * math.sin(a))
        for a in [-math.pi + math.tau * i / 12 for i in range(13)]
    ]
    # This annular mesh uses its own seam and has no axial end caps.
    segments = 96
    vertices = [
        (
            r * math.cos(math.tau * i / segments),
            r * math.sin(math.tau * i / segments),
            h,
        )
        for r, h in profile[:-1]
        for i in range(segments)
    ]
    faces = [
        (
            j * segments + i,
            j * segments + (i + 1) % segments,
            ((j + 1) % 12) * segments + (i + 1) % segments,
            ((j + 1) % 12) * segments + i,
        )
        for j in range(12)
        for i in range(segments)
    ]
    obj = _mesh(name, vertices, faces, [mat], parent)
    for f in obj.data.polygons:
        f.use_smooth = True
    return obj


def _paw(name, parent, center, normal, scale, mat):
    """Five raised enamel pads projected onto a tangent plane."""
    up = Vector((0, -normal.z, normal.y)).normalized()
    if up.z < 0:
        up.negate()
    right = Vector((1, 0, 0))
    specs = [
        (0, -0.19, 0.44, 0.31, 0),
        (-0.51, 0.13, 0.15, 0.23, 0.52),
        (-0.19, 0.43, 0.16, 0.23, 0.22),
        (0.19, 0.43, 0.16, 0.23, -0.22),
        (0.51, 0.13, 0.15, 0.23, -0.52),
    ]
    vertices, faces = [], []
    for x, y, w, h, tilt in specs:
        start = len(vertices)
        for ring, lift in ((1.0, 0.0), (0.94, 0.014), (0.62, 0.034)):
            for i in range(24):
                a = math.tau * i / 24
                u, v = w * ring * math.cos(a), h * ring * math.sin(a)
                dx = x + u * math.cos(tilt) - v * math.sin(tilt)
                dy = y + u * math.sin(tilt) + v * math.cos(tilt)
                vertices.append(
                    tuple(center + scale * (dx * right + dy * up + lift * normal))
                )
        for row in range(2):
            for i in range(24):
                k = start + 24 * row
                faces.append(
                    (k + i, k + (i + 1) % 24, k + 24 + (i + 1) % 24, k + 24 + i)
                )
        faces.append(tuple(range(start + 48, start + 72)))
    return _mesh(name, vertices, faces, [mat], parent)


def _biscuit(mats):
    # Winding around a fish in plan view, with a pinched neck at the tail.
    outline = [
        (0.108, 0.000),
        (0.098, 0.018),
        (0.080, 0.036),
        (0.047, 0.053),
        (0.015, 0.057),
        (-0.013, 0.054),
        (-0.040, 0.038),
        (-0.058, 0.017),
        (-0.071, 0.021),
        (-0.098, 0.043),
        (-0.104, 0.037),
        (-0.101, 0.012),
        (-0.101, -0.012),
        (-0.104, -0.037),
        (-0.098, -0.043),
        (-0.071, -0.021),
        (-0.058, -0.017),
        (-0.040, -0.038),
        (-0.013, -0.054),
        (0.015, -0.057),
        (0.047, -0.053),
        (0.080, -0.036),
        (0.098, -0.018),
    ]
    n = len(outline)
    rows = [
        (0.87, -0.035),
        (0.96, -0.031),
        (1.0, -0.021),
        (1.0, 0.016),
        (0.985, 0.025),
        (0.93, 0.032),
        (0.82, 0.036),
    ]
    verts = [(x * scale, y * scale, z) for scale, z in rows for x, y in outline]
    faces = [tuple(reversed(range(n)))]
    for r in range(len(rows) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i))
    faces.append(tuple(range((len(rows) - 1) * n, len(rows) * n)))
    first_detail = len(faces)
    # Stamped eye and gill arc on the upper surface, like a molded cracker.
    eye = len(verts)
    for i in range(16):
        a = math.tau * i / 16
        verts.append(
            (0.063 + 0.006 * math.cos(a), 0.014 + 0.006 * math.sin(a), 0.03625)
        )
    faces.append(tuple(range(eye, eye + 16)))
    for j in range(9):
        a = -0.9 + 0.225 * j
        for r in (0.031, 0.034):
            verts.append((0.065 - r * math.cos(a), r * math.sin(a), 0.0363))
    for j in range(8):
        q = eye + 16 + 2 * j
        faces.append((q, q + 2, q + 3, q + 1))
    obj = _mesh("Fish biscuit 01", verts, faces, mats)
    for f in obj.data.polygons:
        f.use_smooth = 0 < f.index < first_detail - 1
        if f.index >= first_detail:
            f.material_index = 1
    return obj


def build(bell_xy=(0.0, 0.0), bowl_xy=(1.0, 0.0), count=5, palette=None):
    """Add the table props and return the movable button and shared-mesh fish."""
    palette = palette or {}
    red = _material(
        "Vermilion | baked enamel",
        palette.get("bell", "c92921").lstrip("#"),
        0.255,
        0.16,
        0.42,
    )
    teal = _material(
        "Celadon | glaze", palette.get("bowl", "247875").lstrip("#"), 0.22, 0.02, 0.40
    )
    cream = _material("Warm ivory | porcelain", "f5e5c2", 0.23, 0.0, 0.35)
    brass = _material("Machined champagne brass", "dca95f", 0.245, 0.86)
    dark = _material("Bell shoe | graphite", "29292c", 0.37, 0.48)
    rubber = _material("Non-slip foot", "202026", 0.61)
    toast = _material("Oven-browned salmon biscuit", "bf773c", 0.64)
    _grain(toast, ("95512b", "e3a55a"), 29.0, 0.24, 0.0014)
    crust = _material("Toasted biscuit stamp", "834723", 0.7)

    bell = _root("Desk bell", bell_xy)
    _lathe(
        "Rubber bell foot",
        [(0.367, 0.003), (0.393, 0.006), (0.400, 0.014), (0.40, 0.032), (0.387, 0.041)],
        [rubber],
        bell,
    )
    _lathe(
        "Turned foot",
        [
            (0.388, 0.028),
            (0.422, 0.032),
            (0.441, 0.042),
            (0.449, 0.053),
            (0.450, 0.070),
            (0.447, 0.081),
            (0.436, 0.091),
            (0.429, 0.105),
            (0.428, 0.115),
            (0.415, 0.129),
            (0.39, 0.134),
            (0.36, 0.135),
        ],
        [dark],
        bell,
    )
    _ring("Brass base moulding", 0.445, 0.074, 0.0055, brass, bell)
    _lathe(
        "Lacquered bell",
        [
            (0.370, 0.119),
            (0.399, 0.128),
            (0.403, 0.138),
            (0.401, 0.148),
            (0.391, 0.158),
            (0.385, 0.179),
            (0.379, 0.215),
            (0.365, 0.263),
            (0.344, 0.309),
            (0.316, 0.354),
            (0.284, 0.392),
            (0.247, 0.429),
            (0.204, 0.459),
            (0.159, 0.483),
            (0.119, 0.498),
            (0.081, 0.505),
            (0.048, 0.506),
        ],
        [red],
        bell,
    )
    _ring("Bell hem", 0.395, 0.147, 0.005, brass, bell)
    _lathe(
        "Plunger bushing",
        [
            (0.074, 0.492),
            (0.092, 0.502),
            (0.097, 0.513),
            (0.095, 0.527),
            (0.087, 0.535),
            (0.068, 0.54),
            (0.061, 0.55),
            (0.053, 0.551),
        ],
        [brass],
        bell,
    )
    button = _root("Spring plunger | animate local Z", (0.0, 0.0))
    button.parent = bell
    _lathe(
        "Plunger shaft",
        [(0.041, 0.457), (0.042, 0.612), (0.052, 0.629), (0.066, 0.636)],
        [brass],
        button,
    )
    _lathe(
        "Polished strike cap",
        [
            (0.059, 0.621),
            (0.076, 0.631),
            (0.108, 0.641),
            (0.122, 0.652),
            (0.130, 0.667),
            (0.131, 0.682),
            (0.125, 0.700),
            (0.113, 0.710),
            (0.098, 0.717),
            (0.067, 0.722),
            (0.030, 0.724),
        ],
        [brass],
        button,
    )
    _ring("Plunger edge", 0.129, 0.672, 0.0022, brass, button)
    _paw(
        "Bell paw inlay",
        bell,
        Vector((0, -0.348, 0.310)),
        Vector((0, -0.899, 0.438)).normalized(),
        0.075,
        cream,
    )

    bowl = _root("Stoneware feeder", bowl_xy)
    bowl_profile = [
        (0.329, 0.005),
        (0.349, 0.006),
        (0.366, 0.015),
        (0.373, 0.029),
        (0.383, 0.037),
        (0.399, 0.042),
        (0.429, 0.060),
        (0.462, 0.087),
        (0.487, 0.116),
        (0.505, 0.149),
        (0.516, 0.181),
        (0.520, 0.209),
        (0.518, 0.226),
        (0.510, 0.238),
        (0.498, 0.245),
        (0.483, 0.245),
        (0.468, 0.239),
        (0.458, 0.227),
        (0.450, 0.210),
        (0.439, 0.182),
        (0.423, 0.153),
        (0.402, 0.128),
        (0.375, 0.107),
        (0.342, 0.091),
        (0.308, 0.084),
        (0.268, 0.080),
        (0.025, 0.080),
    ]
    glaze = (
        _material("Dark cobalt | liner", palette["liner"].lstrip("#"), 0.33, 0.17, 0.2)
        if palette.get("liner")
        else cream
    )
    _lathe(
        "Glazed stoneware bowl",
        bowl_profile,
        [teal, glaze],
        bowl,
        {i: 1 for i in range(15, len(bowl_profile) + 1)},
    )
    _ring("Honey rim", 0.5105, 0.235, 0.0040, brass, bowl)
    _ring("Thrown ridge upper", 0.478, 0.104, 0.0027, teal, bowl)
    _ring("Thrown ridge lower", 0.467, 0.093, 0.0024, teal, bowl)
    _paw(
        "Stoneware maker mark",
        bowl,
        Vector((0, -0.517, 0.167)),
        Vector((0, -0.95, -0.31)).normalized(),
        0.070,
        cream,
    )
    snacks = []
    if count:
        first = _biscuit([toast, crust])
        snacks.append(first)
        for i in range(1, count):
            obj = bpy.data.objects.new(f"Fish biscuit {i + 1:02d}", first.data)
            bpy.context.collection.objects.link(obj)
            snacks.append(obj)
    return button, snacks, bowl
