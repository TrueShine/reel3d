"""Hand-bent tube shapes, segmented sign lettering and the articulated neon cat."""

from math import sin, cos, pi, radians, tau
import bpy
import numpy as np
from .geometry import group, mat, add, ell, meshset, grids, mobj, sweep, bez


def phosphor(name, hue, power):
    m = mat(name, hue, 0.22, 0.08, glow=power)
    m.cycles.emission_sampling = "NONE"
    return m


def tube(parent, points, r, material, *, loop=False, soft=True):
    """Bend a physical tube through local xyz coordinates."""
    data = bpy.data.curves.new("Cold cathode", "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = r
    data.bevel_resolution = 3
    data.use_fill_caps = True
    data.resolution_u = 7
    s = data.splines.new("BEZIER" if soft else "POLY")
    nodes = s.bezier_points if soft else s.points
    nodes.add(len(points) - 1)
    for p, v in zip(nodes, points):
        if soft:
            p.co = v
            p.handle_left_type = p.handle_right_type = "AUTO"
        else:
            p.co = (*v, 1)
    s.use_cyclic_u = loop
    data.materials.append(material)
    ob = add("Neon · " + material.name, data, parent)
    ob.visible_shadow = False
    return ob


def ring(parent, x, y, z, rx, rz, r, m):
    return tube(
        parent,
        [
            (x + rx * cos(tau * i / 16), y, z + rz * sin(tau * i / 16))
            for i in range(16)
        ],
        r,
        m,
        loop=True,
    )


def fish(parent, aqua, white, scale=1.0):
    """A miniature sign with a separate, swishing caudal fin."""
    body = group("Flying fish", parent)
    body.scale = (scale,) * 3

    def path(o, points, rad=0.012, loop=False):
        return tube(o, [(x, 0, z) for x, z in points], rad, aqua, loop=loop)

    path(
        body,
        [
            (-0.23, 0),
            (-0.154, 0.086),
            (-0.045, 0.107),
            (0.083, 0.079),
            (0.157, 0),
            (0.083, -0.079),
            (-0.045, -0.107),
            (-0.154, -0.086),
        ],
        0.013,
        True,
    )
    path(body, [(-0.095, 0.096), (-0.068, 0), (-0.095, -0.094)], 0.009)
    path(body, [(-0.015, 0.054), (-0.003, 0), (-0.015, -0.054)], 0.008)
    ell("Pearl eye", body, (-0.154, -0.009, 0.019), (0.019,) * 3, white, n=16)
    fin = group("Fan tail", body, (0.151, 0, 0))
    path(fin, [(0, 0), (0.116, 0.079), (0.10, 0), (0.116, -0.079)], 0.012, True)
    return body, fin


def face_mesh(head, outline, material):
    # Extruded sign case with a domed front and a soft rolled edge.
    xy = np.array(outline)
    a = np.roll(xy, 1, 0)
    b = xy
    c = np.roll(xy, -1, 0)
    d = np.roll(xy, -2, 0)
    dense = np.stack(
        [
            0.5
            * (
                (2 * b)
                + (c - a) * u
                + (2 * a - 5 * b + 4 * c - d) * u**2
                + (-a + 3 * b - 3 * c + d) * u**3
            )
            for u in np.arange(8) / 8
        ],
        1,
    ).reshape(-1, 2)
    radii = [
        (0.001, 0.43),
        (0.62, 0.37),
        (0.915, 0.205),
        (0.984, 0.086),
        (1, -0.039),
        (0.99, -0.143),
        (0.94, -0.244),
        (0.81, -0.34),
        (0.61, -0.412),
        (0.35, -0.461),
        (0.001, -0.48),
    ]
    verts = []
    # Ease the points of the ears into the smooth forehead rather than
    # running a ridge from ear to nose.
    for r, y in radii:
        for x, z in dense:
            length = max(0.1, ((x / 0.901) ** 2 + (z / 0.64) ** 2) ** 0.5)
            w = min(1.0, max(0.0, (1.0 - r) * 5.5))
            fac = r * (1.0 - w + w / length)
            verts.append((x * fac, y, z * fac))
    faces = grids(len(dense), len(radii))
    ob = mobj("Domed violet glass", verts, [f[::-1] for f in faces], material, head)
    sub = ob.modifiers.new("Glass polish", "SUBSURF")
    sub.render_levels = sub.levels = 1
    return ob


def build(palette):
    pink = phosphor("Orchid plasma", palette.get("cat", "ff008f").lstrip("#"), 5.35)
    blush = phosphor("Peach", "ff566d", 2.4)
    cream = phosphor("Marshmallow", "fff2e5", 2.28)
    gold = phosphor("Citrine", "ffae1a", 3.3)
    aqua = phosphor("Blue lagoon", "28ffee", 2.7)
    coating = mat("Amethyst enamel", "38112f", 0.315, 0.29, glow=0.14)
    bs = coating.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Coat Weight"].default_value = 0.32
    bs.inputs["Coat Roughness"].default_value = 0.22
    black = mat("Obsidian", "09021d", 0.24, 0.22)
    head = group("Pang · face")
    body = group("Pang · seated")
    half = [
        (0, 0.596),
        (0.225, 0.568),
        (0.365, 0.554),
        (0.679, 0.882),
        (0.739, 0.904),
        (0.785, 0.852),
        (0.8, 0.408),
        (0.795, 0.313),
        (0.881, 0.042),
        (0.862, -0.191),
        (0.729, -0.416),
        (0.47, -0.552),
        (0, -0.616),
    ]
    outline = half + [(-x, z) for x, z in half[-2:0:-1]]
    face_mesh(head, outline, coating)
    tube(
        head,
        [(0.994 * x, -0.161, 0.994 * z) for x, z in outline],
        0.029,
        pink,
        loop=True,
    )
    eyes = []
    for side in (-1, 1):

        def arc(path, r, material, y=-0.385):
            return tube(head, [(x * side, y, z) for x, z in path], r, material)

        arc(
            [(0.50, 0.483), (0.665, 0.674), (0.698, 0.685), (0.701, 0.409)],
            0.018,
            blush,
            -0.309,
        )
        eye = group("Soft blink", head, (side * 0.32, -0.445, 0.005))
        ell("Lens", eye, (0, 0, 0), (0.159, 0.056, 0.198), cream, n=40)
        pupil = group("Curious", eye, (0, -0.047, 0))
        ell("Pupil", pupil, (0, -0.016, 0), (0.094, 0.032, 0.135), black, n=40)
        ell(
            "Catch light",
            pupil,
            (-0.033, -0.045, 0.056),
            (0.035, 0.012, 0.039),
            cream,
            n=24,
        )
        ell(
            "Catch light",
            pupil,
            (0.033, -0.043, -0.047),
            (0.014, 0.009, 0.016),
            aqua,
            n=16,
        )
        eyes.append((eye, pupil))
        arc(
            [(0.0, -0.138), (0.035, -0.183), (0.093, -0.187), (0.14, -0.139)],
            0.014,
            cream,
            -0.483,
        )
        for j in range(2):
            arc(
                [
                    (0.591, -0.132 - 0.077 * j),
                    (0.82, -0.099 - 0.108 * j),
                    (1.03 - 0.046 * j, -0.067 - 0.174 * j),
                ],
                0.013,
                pink,
                -0.335,
            )
        for j in range(3):
            arc(
                [(0.432 + j * 0.043, -0.16), (0.416 + j * 0.043, -0.213)],
                0.011,
                blush,
                -0.421,
            )
    for i in (-1, 0, 1):
        tube(
            head,
            [
                (i * 0.124, -0.368, 0.45 - abs(i) * 0.028),
                (i * 0.097, -0.42, 0.33 + abs(i) * 0.026),
            ],
            0.014,
            pink,
        )
    ell("Nose", head, (0, -0.49, -0.104), (0.05, 0.025, 0.034), blush)
    star = [
        (
            0.702 + 0.096 * cos(i * pi / 4) * (0.43 if i % 2 else 1),
            -0.35,
            0.51 + 0.126 * sin(i * pi / 4) * (0.43 if i % 2 else 1),
        )
        for i in range(8)
    ]
    tube(head, star, 0.013, gold, loop=True, soft=False)
    ell("Breast", body, (0, 0, 0.992), (0.59, 0.56, 0.965), coating, n=48)
    ring(body, 0, -0.105, 0.986, 0.621, 0.942, 0.027, pink)
    for side in (-1, 1):
        ell("Haunch", body, (side * 0.427, 0.015, 0.389), (0.315, 0.5, 0.389), coating)
        ring(body, side * 0.427, -0.136, 0.389, 0.309, 0.36, 0.021, pink)
    # The collar hangs slightly below the bottom of the chin.
    tube(
        body,
        [(-0.49, -0.33, 1.412), (0, -0.567, 1.332), (0.49, -0.33, 1.412)],
        0.034,
        aqua,
    )
    ell("Moon tag", body, (0, -0.586, 1.239), (0.091, 0.025, 0.106), gold)
    ell("Moon cutout", body, (0.028, -0.612, 1.271), (0.074, 0.022, 0.083), coating)
    arms = []
    for side in (-1, 1):
        foot = group("Mittens")
        ell("Paw", foot, (0, -0.087, 0), (0.204, 0.211, 0.16), coating)
        ring(foot, 0, -0.161, 0, 0.196, 0.15, 0.024, pink)
        for i in (-1, 1):
            tube(
                foot,
                [(0.054 * i, -0.283, -0.02), (0.056 * i, -0.245, -0.123)],
                0.011,
                blush,
            )
        n = 28
        foreleg = mobj("Silicone sleeve", [(0, 0, 0)] * (n * 24), grids(n, 24), coating)
        seams = [tube(None, [(0, 0, 0)] * 24, 0.015, pink, soft=False) for i in (-1, 1)]
        arms.append((foot, foreleg, seams))
    tail = tube(body, [(0, 0, 0)] * 9, 0.047, pink)
    tip = ell("Beacon", body, (0, 0, 0), (0.061,) * 3, cream, n=20)

    def pose(
        t,
        *,
        yaw=0,
        pitch=0,
        tilt=0,
        lean=0,
        look=(0, 0),
        eyes_open=1,
        paw=(0.28, -0.74, 0.166),
        reach=0,
        ear=0,
        nod=0,
        offset=0,
    ):
        sway = 0.037 * sin(t * 3.15)
        body.location = (offset, 0.035, 0)
        body.scale.z = 1.0 + 0.016 * sin(t * 3.8) - 0.063 * lean
        head.location = (
            offset + 0.035 + 0.05 * lean + sway,
            -0.289 - 0.367 * lean,
            2.174 + 0.024 * sin(t * 3.85) - 0.334 * lean + nod + 0.038 * ear,
        )
        head.rotation_euler = tuple(map(radians, (pitch * 0.87, tilt, yaw)))
        for eye, pupil in eyes:
            eye.scale.z = max(0.051, eyes_open)
            pupil.location.x = look[0] * 0.153
            pupil.location.z = look[1] * 0.114
        for i, (foot, sleeve, seams) in enumerate(arms):
            k = i * 2 - 1
            end = paw if i else (-0.432 + offset, -0.716, 0.169)
            foot.location = end
            start = (0.38 * k + offset, -0.207, 1.371 - 0.152 * lean)
            path = bez(
                start,
                (start[0] + k * 0.114, -0.391, 1.148 - 0.236 * reach * i),
                (end[0], end[1] + 0.263, end[2] + 0.351 - 0.356 * reach * i),
                end,
                24,
            )
            meshset(
                sleeve, sweep(path, 0.15 - 0.028 * np.sin(np.linspace(0, pi, 24)), 28)
            )
            for edge, seam in zip((-1, 1), seams):
                for j, point in enumerate(seam.data.splines[0].points):
                    x, y, z = path[j]
                    point.co = (
                        x + edge * (0.144 - 0.027 * sin(j * pi / 23)),
                        y - 0.052,
                        z,
                        1,
                    )
        u = sin(t * 2.63)
        tailpts = [
            (-0.315, 0.27, 0.27),
            (-0.78, 0.31, 0.176),
            (-1.057, 0.253, 0.339),
            (-1.134, 0.24, 0.706),
            (-1.058 + 0.068 * u, 0.282, 1.145),
            (-0.988 + 0.089 * u, 0.296, 1.284 + 0.052 * u),
            (-1.05 + 0.13 * u, 0.302, 1.415 + 0.05 * u),
            (-1.17 + 0.154 * u, 0.301, 1.41),
            (-1.203 + 0.168 * u, 0.31, 1.314 - 0.085 * u),
        ]
        for pt, pos in zip(tail.data.splines[0].bezier_points, tailpts):
            pt.co = pos
        tip.location = tailpts[-1]

    return pose
