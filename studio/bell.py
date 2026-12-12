"""One bell, two possible casts. Biscuits by day, live neon signs at night."""

from math import sin, cos, pi
from . import props, neon
from .motion import bell_action, impacts, crumbs, smooth

BELL = (0.55, -1.365)
BOWL = (-0.567, -1.678)


def build(script, actor):
    hits = impacts(script)
    luminous = script.get("style", "neon") == "neon"
    palette = script.get("palette", {})
    button, snacks, bowl = props.build(
        BELL, BOWL, 0 if luminous else len(hits), palette
    )
    if luminous:
        aqua = neon.phosphor(
            "Live catch", palette.get("fish", "03faff").lstrip("#"), 4.1
        )
        white = neon.phosphor("Pearl", "feffdb", 4.5)
        gold = neon.phosphor("Warm rim", "ff7818", 3.7)
        snacks = [neon.fish(None, aqua, white) for _ in hits]
        props._ring("Port light", 0.414, 0.124, 0.008, gold, button.parent)
        props._ring("Rim light", 0.509, 0.234, 0.007, aqua, bowl)
    escape = script.get("escape", script["duration"] + 1)

    def update(t):
        pose, button.location.z = bell_action(script, t)
        actor(t, **pose)
        for index, (snack, at) in enumerate(zip(snacks, hits)):
            dt = t - at
            (x, y, z), rotation, scale = crumbs(index, dt)
            if not luminous:
                snack.hide_render = dt < -0.42
                snack.location = (BOWL[0] + x, BOWL[1] + y, z)
                snack.rotation_euler = rotation
                snack.scale = (scale,) * 3
                continue
            body, fin = snack
            start = max(at, escape + 0.114 * index)
            swim = t - start
            u = smooth(0, 1.72, swim)
            size = (0.864 if not index else 0.437) * smooth(-0.38, -0.22, dt)
            radius = 0.29 + 0.69 * u
            # Each sign bank-turns into a widening helix around the cat.
            phase = 6.63 * u + 0.35 * index
            out_x = radius * sin(phase) + 0.14
            out_y = -0.48 - 1.4 * cos(phase)
            mix = smooth(0, 0.31, swim)
            body.location = (
                (BOWL[0] + x) * (1 - mix) + out_x * mix,
                (BOWL[1] + y) * (1 - mix) + out_y * mix,
                z + 0.037 + 4.13 * u + 0.12 * mix * sin(phase),
            )
            body.scale = (size * (1 + 1.07 * mix),) * 3
            body.rotation_euler = (
                -1.21 * (1 - mix) + 0.085 * sin(t * 8 + index),
                rotation[1] * (1 - mix) + (0.21 + 0.19 * sin(t * 6 + index)) * mix,
                (0.12 + 0.55 * sin(index * 2.75)) * (1 - mix)
                + (pi + 0.21 * sin(phase)) * mix,
            )
            fin.rotation_euler.y = 0.37 * sin(15 * t + index)

    return update
