"""Three cups, three answers. All transforms depend only on elapsed seconds."""

from math import cos, exp, pi, radians, sin

import bpy
from mathutils import Vector

from . import props
from .motion import acting, smooth, track


# Cup indices begin at slots 0, 1 and 2. Each exchange has an opposing arc.
SLOTS = (-0.68, 0.0, 0.68)
TABLE_Y = -1.59
SWAPS = ((1.65, 2.31, 0, 1), (2.40, 3.04, 0, 2), (3.14, 3.74, 1, 2), (3.85, 4.44, 0, 1))
TAPS = (5.65, 6.62, 7.60)
RIM = 0.279
SIDE_REST = radians(100.65)


def _luminous(name, color, strength, metallic=0.12):
    mat = props._material(name, color, 0.26, metallic, 0.24)
    p = mat.node_tree.nodes.get("Principled BSDF")
    p.inputs["Emission Color"].default_value = props._linear(color)
    p.inputs["Emission Strength"].default_value = strength
    return mat


def _make_cup(index, body, inner, glow):
    root = props._root(
        ("Verdigris", "Amethyst", "Copper")[index] + " game cup", (0.0, 0.0)
    )
    # Trace the cavity ceiling, inner wall, rolled lip, outside and foot.
    # The interior is visible from the camera after the cup tips over.
    profile = [
        (0.014, 0.405),
        (0.177, 0.405),
        (0.190, 0.397),
        (0.194, 0.386),
        (0.250, 0.037),
        (0.251, 0.021),
        (0.256, 0.011),
        (0.265, 0.004),
        (0.273, 0.005),
        (0.278, 0.012),
        (0.279, 0.023),
        (0.274, 0.035),
        (0.271, 0.041),
        (0.215, 0.391),
        (0.212, 0.414),
        (0.205, 0.427),
        (0.193, 0.434),
        (0.180, 0.435),
        (0.173, 0.434),
        (0.168, 0.429),
        (0.164, 0.425),
        (0.019, 0.425),
    ]
    props._lathe(
        "Double-wall enamel tumbler",
        profile,
        [body, inner],
        root,
        {k: 1 for k in range(8)},
    )
    props._ring("Luminous rolled lip", 0.275, 0.031, 0.0048, glow, root)
    props._ring("Light at upper collar", 0.215, 0.392, 0.0028, glow, root)
    props._paw(
        "Illuminated maker's paw",
        root,
        Vector((0.0, -0.251, 0.183)),
        Vector((0, -1, 0.16)).normalized(),
        0.067,
        glow,
    )
    return root


def _places(t):
    places = list(SLOTS)
    for start, end, a, b in SWAPS:
        if t < start:
            break
        if t >= end:
            places[a], places[b] = places[b], places[a]
            continue
        u = smooth(start, end, t)
        dx = places[b] - places[a]
        lateral = sin(pi * u) * 0.38
        result = [(x, TABLE_Y) for x in places]
        result[a] = (places[a] + dx * u, TABLE_Y + lateral)
        result[b] = (places[b] - dx * u, TABLE_Y - lateral)
        return result
    return [(x, TABLE_Y) for x in places]


def _tilt(t, tap):
    dt = t - tap
    # A paw starts the rotation, then gravity takes over. The rolled rim
    # catches the counter with one small rebound before the side comes to rest.
    fall = smooth(0, 0.38, dt)
    bounce = sin(pi * smooth(0.38, 0.61, dt)) * 0.091
    return SIDE_REST * fall - bounce


def build(script, actor):
    palette = script.get("palette", {})
    shell = ("174c46", "4d3166", "763e30")
    light = ("41ffd6", "e8aaff", "ff9a59")
    interior = props._material("Smoke ceramic | inner glaze", "555767", 0.27, 0.2, 0.32)
    cups = []
    for i, key in enumerate(("jade", "violet", "copper")):
        body = props._material(
            key + " | metallic glaze",
            palette.get(key, shell[i]).lstrip("#"),
            0.24,
            0.46,
            0.42,
        )
        cups.append(
            _make_cup(
                i,
                body,
                interior,
                _luminous(key + " | luminous pinstripe", light[i], 1.9),
            )
        )
    toast = _luminous("Golden fish | phosphor", "ffc438", 1.36)
    props._grain(toast, ("bd6b20", "ffcf55"), 27.0, 0.20, 0.0015)
    stamp = props._material("Fish | toasted stamp", "87502a", 0.56)
    original = props._biscuit([toast, stamp])
    fish = [original]
    for i in (1, 2):
        linked = bpy.data.objects.new(f"Golden fish {i + 1}", original.data)
        bpy.context.collection.objects.link(linked)
        fish.append(linked)
    for i, obj in enumerate(fish):
        obj.scale = (1.63,) * 3
        obj.rotation_euler.z = (0.18, -0.22, 0.32)[i]
    resting = _places(5)
    reveals = {
        cup: TAPS[slot]
        for slot, cup in enumerate(sorted(range(3), key=lambda i: -resting[i][0]))
    }
    paw = [[0, 0.29, -0.71, 0.166, 0], [5.04, 0.29, -0.71, 0.166, 0]]
    for x, tap in zip(reversed(SLOTS), TAPS):
        paw.extend(
            [
                [tap - 0.26, x, -1.34, 0.84, 0.94],
                [tap - 0.08, x, -1.61, 0.678, 1],
                [tap, x, -1.66, 0.579, 1],
                [tap + 0.18, x, -1.44, 0.512, 1],
                [tap + 0.34, x, -1.29, 0.73, 0.93],
            ]
        )
    paw.extend([[8.43, 0.27, -0.74, 0.18, 0.05], [8.74, 0.29, -0.71, 0.166, 0]])

    def update(t):
        pose = acting(script, t)
        px, py, pz, reach = track(paw, t)
        # Pull the full row toward the viewer during the reaction cut.
        # The fallen tumblers then clear both resting paws.
        slide = 0.274 * smooth(4.46, 5.17, t)
        py -= slide * reach
        ear = max(exp(-(((t - at - 0.13) / 0.15) ** 2)) for at in TAPS)
        actor(
            t,
            **pose,
            paw=(px, py, pz),
            reach=reach,
            ear=ear,
            offset=-0.09 * smooth(6.75, 7.5, t) * (1 - smooth(7.95, 8.55, t)),
        )
        for i, (x, y) in enumerate(_places(t)):
            y -= slide
            fish[i].location = (x, y, 0.059)
            angle = _tilt(t, reveals[i])
            # Roll about the physical contact point on the rear of the rim.
            lift = 0.80 * (1 - smooth(0.70, 1.44, t)) if i == 1 else 0.0
            cups[i].location = (x, y + RIM * (1 - cos(angle)), lift + RIM * sin(angle))
            cups[i].rotation_euler.x = -angle

    return update
