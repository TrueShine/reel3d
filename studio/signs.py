"""Scripted miniature glass signs, seen from -Y with Z up."""

from math import cos, pi, radians, sin, tau

from . import motion, neon
from .geometry import ell, group, mat, mobj


def _line(root, points, radius, material, *, y=-0.025, loop=False, soft=True):
    return neon.tube(
        root, [(x, y, z) for x, z in points], radius, material, loop=loop, soft=soft
    )


def _corners(vertices, fraction=0.13):
    """Replace each sharp corner with a short quadratic bend."""
    points = []
    for i, (x, z) in enumerate(vertices):
        a, b = vertices[i - 1], vertices[(i + 1) % len(vertices)]
        ax, az = x + fraction * (a[0] - x), z + fraction * (a[1] - z)
        bx, bz = x + fraction * (b[0] - x), z + fraction * (b[1] - z)
        for u in (0, 0.25, 0.5, 0.75, 1):
            v = 1 - u
            points.append(
                (
                    v * v * ax + 2 * u * v * x + u * u * bx,
                    v * v * az + 2 * u * v * z + u * u * bz,
                )
            )
    return points


def _case(root, outline, surface):
    n = len(outline)
    # Looking into +Y, counterclockwise x/z winding faces the camera.
    twice_area = sum(
        x * outline[(i + 1) % n][1] - z * outline[(i + 1) % n][0]
        for i, (x, z) in enumerate(outline)
    )
    if twice_area < 0:
        outline = outline[::-1]
    vertices = [(x, y, z) for y in (0.001, 0.041) for x, z in outline]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    faces.extend((i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n))
    case = mobj("Glazed sign casing", vertices, faces, surface, root)
    for polygon in case.data.polygons:
        polygon.use_smooth = False
    bevel = case.modifiers.new("Rolled housing edge", "BEVEL")
    bevel.width = 0.006
    bevel.segments = 3


def _bus(root, ink, p):
    # A low-floor city bus with a sloped windshield, two wheel openings
    # and a double-leaf front door. Leave the rear overhang visibly longer.
    outer = [
        (-0.488, -0.084),
        (-0.488, 0.155),
        (-0.469, 0.186),
        (-0.413, 0.208),
        (0.308, 0.208),
        (0.386, 0.191),
        (0.427, 0.146),
        (0.482, 0.027),
        (0.487, -0.117),
        (0.457, -0.131),
        (0.380, -0.131),
        (0.366, -0.081),
        (0.346, -0.053),
        (0.31, -0.038),
        (0.270, -0.041),
        (0.236, -0.061),
        (0.217, -0.091),
        (0.21, -0.132),
        (-0.161, -0.132),
        (-0.172, -0.084),
        (-0.194, -0.054),
        (-0.232, -0.038),
        (-0.27, -0.041),
        (-0.304, -0.065),
        (-0.324, -0.095),
        (-0.328, -0.132),
        (-0.467, -0.132),
    ]
    outline = _corners(outer, 0.16)
    _case(root, outline, p["enamel"])
    _line(root, outline, 0.012, ink, loop=True, soft=False)
    # Passenger glazing and the two pillars form one continuous window band.
    windows = _corners(
        [
            (-0.446, 0.043),
            (-0.446, 0.148),
            (-0.426, 0.165),
            (0.025, 0.165),
            (0.032, 0.150),
            (0.032, 0.043),
        ],
        0.16,
    )
    _line(root, windows, 0.0085, p["aqua"], loop=True, soft=False)
    for x in (-0.284, -0.133):
        _line(root, [(x, 0.044), (x, 0.162)], 0.006, p["aqua"])
    doors = _corners(
        [
            (0.065, -0.109),
            (0.065, 0.147),
            (0.078, 0.164),
            (0.196, 0.164),
            (0.211, 0.147),
            (0.211, -0.109),
        ],
        0.13,
    )
    _line(root, doors, 0.0085, p["cream"], loop=True, soft=False)
    _line(root, [(0.138, -0.105), (0.138, 0.157)], 0.0055, p["cream"])
    windshield = _corners(
        [(0.25, 0.045), (0.25, 0.159), (0.329, 0.159), (0.364, 0.141), (0.42, 0.045)],
        0.15,
    )
    _line(root, windshield, 0.008, p["aqua"], loop=True, soft=False)
    _line(root, [(-0.438, 0.005), (-0.225, 0.005), (0.025, 0.005)], 0.007, ink)
    _line(root, [(0.434, -0.020), (0.464, -0.020)], 0.013, p["cream"])
    _line(root, [(-0.475, -0.032), (-0.475, -0.005)], 0.009, p["ruby"])
    # Three amber marker lamps are legible without lettering at small sizes.
    for x in (0.261, 0.287, 0.313):
        ell(
            "Roof marker",
            root,
            (x, -0.028, 0.187),
            (0.006, 0.009, 0.006),
            p["gold"],
            n=12,
        )
    wheels = []
    for x in (-0.246, 0.293):
        wheel = group("Spinning wheel", root, (x, -0.015, -0.129))
        neon.ring(wheel, 0, -0.009, 0, 0.071, 0.071, 0.012, p["cream"])
        neon.ring(wheel, 0, -0.016, 0, 0.044, 0.044, 0.005, ink)
        for j in range(3):
            a = j * tau / 3
            _line(
                wheel,
                [
                    (0.009 * cos(a), 0.009 * sin(a)),
                    (0.033 * cos(a + 0.20), 0.033 * sin(a + 0.20)),
                ],
                0.0048,
                p["aqua"],
                y=-0.023,
            )
        ell("Hubcap", wheel, (0, -0.024, 0), (0.012, 0.007, 0.012), p["cream"], n=12)
        wheels.append(wheel)
    return wheels


def _star(root, ink, p):
    corners = [
        (
            (0.532 if i % 2 == 0 else 0.255) * cos(pi / 2 + i * pi / 5),
            (0.532 if i % 2 == 0 else 0.255) * sin(pi / 2 + i * pi / 5),
        )
        for i in range(10)
    ]
    outline = _corners(corners, 0.135)
    scale = 0.971 / (max(x for x, z in outline) - min(x for x, z in outline))
    mid = (max(z for x, z in outline) + min(z for x, z in outline)) / 2
    outline = [(x * scale, (z - mid) * scale) for x, z in outline]
    _case(root, outline, p["enamel"])
    _line(root, outline, 0.016, ink, loop=True, soft=False)
    for side in (-1, 1):
        ell(
            "Button eye",
            root,
            (side * 0.105, -0.038, 0.005),
            (0.023, 0.012, 0.035),
            p["cream"],
            n=16,
        )
        _line(root, [(side * 0.159, -0.053), (side * 0.193, -0.049)], 0.009, p["blush"])
    _line(
        root,
        [
            (-0.057, -0.057),
            (-0.033, -0.079),
            (0, -0.086),
            (0.036, -0.077),
            (0.057, -0.056),
        ],
        0.0115,
        p["gold"],
    )


def _other(root, kind, ink, p):
    if kind == "heart":
        _line(
            root,
            [
                (0, 0.170),
                (-0.132, 0.318),
                (-0.283, 0.343),
                (-0.433, 0.259),
                (-0.475, 0.112),
                (-0.432, -0.030),
                (-0.269, -0.212),
                (0, -0.399),
                (0.269, -0.212),
                (0.432, -0.03),
                (0.475, 0.112),
                (0.433, 0.259),
                (0.283, 0.343),
                (0.132, 0.318),
            ],
            0.017,
            ink,
            loop=True,
        )
        _line(
            root, [(-0.357, 0.134), (-0.333, 0.206), (-0.263, 0.245)], 0.010, p["cream"]
        )
    elif kind == "moon":
        crescent = [
            (0.415, 0.344),
            (0.175, 0.457),
            (-0.082, 0.450),
            (-0.320, 0.321),
            (-0.459, 0.095),
            (-0.452, -0.163),
            (-0.310, -0.372),
            (-0.081, -0.464),
            (0.168, -0.431),
            (0.370, -0.301),
            (0.475, -0.114),
            (0.305, -0.197),
            (0.116, -0.206),
            (-0.037, -0.108),
            (-0.096, 0.053),
            (-0.059, 0.206),
            (0.079, 0.331),
            (0.240, 0.375),
        ]
        _line(root, _corners(crescent, 0.14), 0.018, ink, loop=True, soft=False)
        _line(
            root,
            [(-0.312, 0.120), (-0.29, 0.084), (-0.252, 0.073), (-0.223, 0.088)],
            0.011,
            p["cream"],
        )
    else:
        neon.ring(root, 0, 0, 0, 0.479, 0.477, 0.014, ink)
        _line(
            root, [(-0.34, 0.17), (-0.285, 0.254), (-0.195, 0.313)], 0.012, p["cream"]
        )
        _line(root, [(0.225, -0.331), (0.275, -0.286)], 0.007, p["aqua"])


def _festival(root, kind, ink, p):
    """Small enamel props with a phosphor rim and inset details."""
    def trim(points, material, radius=0.014, soft=True):
        _line(root, points, radius, material, y=-0.048, soft=soft)

    def badge(points, rounding=0.12):
        contour = _corners(points, rounding)
        _case(root, contour, p["enamel"])
        _line(root, contour, 0.018, ink, loop=True, soft=False)

    if kind == "umbrella":
        trim([(0, 0.47), (0, -0.28), (0.013, -0.395), (0.121, -0.44),
              (0.198, -0.365)], p["gold"], 0.023)
        badge([(-0.495, -0.025), (-0.451, 0.144), (-0.333, 0.297),
               (-0.18, 0.388), (0, 0.427), (0.18, 0.388), (0.333, 0.297),
               (0.451, 0.144), (0.495, -0.025), (0.333, 0.047),
               (0.17, -0.025), (0, 0.047), (-0.17, -0.025), (-0.333, 0.047)])
        for side in (-1, 1):
            trim([(0, 0.418), (side * 0.13, 0.241), (side * 0.17, 0)], p["cream"], 0.01)
    elif kind == "cloud":
        outline = [(-0.294, -0.232), (-0.431, -0.196), (-0.499, -0.07),
                   (-0.482, 0.034), (-0.393, 0.144), (-0.278, 0.144),
                   (-0.198, 0.253), (-0.065, 0.32), (0.085, 0.3),
                   (0.194, 0.209), (0.23, 0.134), (0.362, 0.129),
                   (0.462, 0.041), (0.491, -0.074), (0.44, -0.182), (0.31, -0.232)]
        badge(outline, 0.44)
        for x in (-0.126, 0.126):
            trim([(x - 0.04, 0.013), (x, -0.015), (x + 0.04, 0.013)], p["aqua"])
        trim([(-0.04, -0.095), (0, -0.071), (0.04, -0.095)], p["blush"])
    elif kind == "drop":
        badge([(0, 0.53), (-0.195, 0.254), (-0.35, 0.036), (-0.38, -0.176),
               (-0.296, -0.356), (-0.141, -0.473), (0, -0.497),
               (0.141, -0.473), (0.296, -0.356), (0.38, -0.176),
               (0.35, 0.036), (0.195, 0.254)], 0.28)
        trim([(-0.254, -0.17), (-0.266, -0.053), (-0.214, 0.095)], p["cream"], 0.024)
    elif kind == "bolt":
        badge([(0.044, 0.51), (0.36, 0.51), (0.081, 0.097),
               (0.358, 0.097), (-0.259, -0.529), (-0.101, -0.062),
               (-0.392, -0.062)], 0.064)
        trim([(0.089, 0.431), (-0.178, 0.046)], p["cream"], 0.012, False)
    elif kind == "music":
        for x, z in [(-0.31, -0.332), (0.267, -0.17)]:
            neon.ring(root, x, -0.024, z, 0.157, 0.112, 0.031, ink)
            ell("Note", root, (x, 0, z), (0.152, 0.034, 0.108), p["enamel"], n=24)
            trim([(x + 0.146, z), (x + 0.146, z + 0.65)], ink, 0.025, False)
        for offset in (0, -0.124):
            trim([(-0.164, 0.318 + offset), (0.413, 0.48 + offset)], ink, 0.023, False)
    elif kind == "gift":
        badge([(-0.4, -0.43), (0.4, -0.43), (0.4, 0.045), (0.468, 0.045),
               (0.468, 0.215), (-0.468, 0.215), (-0.468, 0.045), (-0.4, 0.045)], 0.055)
        trim([(-0.448, 0.05), (0.448, 0.05)], ink, 0.016, False)
        for side in (-1, 1):
            trim([(side * 0.073, -0.427), (side * 0.073, 0.215)], p["gold"], 0.014, False)
            trim([(0, 0.217), (side * 0.153, 0.431), (side * 0.278, 0.441),
                  (side * 0.323, 0.337), (side * 0.247, 0.231), (0, 0.217)],
                 p["gold"], 0.018)
    else:
        raise ValueError(f"Unknown sign shape {kind!r}")


def build(script, actor):
    """Build once and return an update function that can seek to any second."""
    p = {
        name: neon.phosphor(name, color, power)
        for name, color, power in (
            ("cream", "fff0d2", 1.85),
            ("aqua", "58fcf4", 2.25),
            ("ruby", "ff443e", 2.15),
            ("gold", "ffbe42", 2.15),
            ("blush", "ff6694", 2.05),
        )
    }
    p["enamel"] = mat("Midnight sign enamel", "18102f", 0.29, 0.26, glow=0.13)
    colors = {}
    items = []
    for desc in script["signs"]:
        kind = desc["shape"]
        hue = desc["color"].lstrip("#")
        if hue not in colors:
            colors[hue] = neon.phosphor("Sign glass " + hue, hue, 2.75)
        ink = colors[hue]
        root = group("Sign · " + kind)
        wheels, fin = [], None
        if kind == "bus":
            wheels = _bus(root, ink, p)
        elif kind == "star":
            _star(root, ink, p)
        elif kind == "fish":
            body, fin = neon.fish(root, ink, p["cream"], 1.91)
            body.location.x = -0.034
        elif kind in ("heart", "moon", "bubble"):
            _other(root, kind, ink, p)
        else:
            _festival(root, kind, ink, p)
        keys = desc["keys"]
        # Roll the hubs by horizontal distance divided by the working radius.
        wheel_track = [[keys[0][0], 0.0]]
        for a, b in zip(keys, keys[1:]):
            travel = (b[1] - a[1]) / (0.071 * max(0.25, (b[4] + a[4]) * 0.5))
            wheel_track.append([b[0], wheel_track[-1][1] + travel])
        items.append(
            (root, tuple(root.children_recursive), keys, wheels, wheel_track, fin)
        )

    def update(t):
        pose = motion.acting(script, t)
        if script.get("paw"):
            x, y, z, reach = motion.track(script["paw"], t)
            pose.update(paw=(x, y, z), reach=reach)
        actor(t, **pose)
        for root, children, keys, wheels, wheel_track, fin in items:
            x, y, z, scale, roll = motion.track(keys, t)
            root.location = (x, y, z)
            root.rotation_euler.y = radians(roll)
            root.scale = (scale,) * 3
            hidden = scale == 0
            for obj in children:
                if obj.hide_render != hidden:
                    obj.hide_render = obj.hide_viewport = hidden
            if wheels:
                angle = motion.track(wheel_track, t)[0]
                for wheel in wheels:
                    wheel.rotation_euler.y = angle
            if fin is not None:
                phase = min(max(t, keys[0][0]), keys[-1][0])
                fin.rotation_euler.z = 0.35 * sin(phase * 9.3)

    return update
