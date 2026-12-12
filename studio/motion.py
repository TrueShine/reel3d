"""Absolute-time curves shared by the animation, audio and camera tracks."""

from math import cos, exp, sin


def smooth(a, b, t):
    x = min(1.0, max(0.0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def track(keys, t):
    """Cubic interpolation of [second, *values] control points."""
    if t <= keys[0][0]:
        return keys[0][1:]
    for a, b in zip(keys, keys[1:]):
        if t < b[0]:
            u = smooth(a[0], b[0], t)
            return [x + u * (y - x) for x, y in zip(a[1:], b[1:])]
    return keys[-1][1:]


def acting(script, t):
    yaw, pitch, tilt, lean, x, z = track(script["acting"], t)
    blink = min(
        [1.0] + [smooth(0.008, width, abs(t - cue)) for cue, width in script["blinks"]]
    )
    return dict(
        yaw=yaw, pitch=pitch, tilt=tilt, lean=lean, look=(x, z), eyes_open=blink
    )


def bell_action(script, t):
    poses = acting(script, t)
    strikes = [p[0] for p in script["presses"]]
    dt = t - min(strikes, key=lambda a: abs(t - a))
    # A broad lift with a short, stiffer plunger spring near the impact.
    hover = smooth(-0.18, -0.038, dt) * (1 - smooth(0.036, 0.181, dt))
    compression = smooth(-0.042, 0, dt) * (1 - smooth(0.036, 0.103, dt))
    reach = max(
        smooth(a - 0.63, a - 0.265, t) * (1 - smooth(a + 0.25, a + 0.75, t))
        for a in strikes
    )
    travel = -0.087 * compression
    paw_z = 0.166 + reach * (0.724 + 0.166 - 0.166 + 0.326 * (1 - hover) + travel)
    poses.update(
        paw=(
            0.23 + reach * (0.255 + 0.036 * (1 - hover)),
            -0.72 - 0.497 * reach,
            paw_z,
        ),
        reach=reach,
        nod=-0.069 * hover + 0.013 * sin(t * 7.7),
        ear=max(exp(-(((t - a - 0.107) / 0.122) ** 2)) for a in strikes),
    )
    return poses, travel


def impacts(script):
    return sorted(
        t + delay + i * 0.083
        for t, count, delay in script["presses"]
        for i in range(count)
    )


def crumbs(i, dt):
    """A spinning free fall, two successively smaller rebounds, then rest."""
    angle = 2.4 * i
    radius = [0, 0.235, 0.24, 0.246, 0.27, 0.245, 0.25][i % 7]
    x, y = radius * cos(angle), radius * sin(angle)
    scale = 1.39 if i == 0 else 1.21
    base = 0.08 + 0.035 * scale + 0.088 * (i // 7)
    rise = 0
    if dt < 0:
        rise = 29 * dt**2
    elif dt < 0.165:
        rise = 27 * dt * (0.165 - dt)
    elif dt < 0.245:
        rise = 27 * (dt - 0.165) * (0.245 - dt)
    tumble = min(0, dt) + rise * 0.046
    return (
        (x + 0.36 * tumble, y + 0.21 * tumble, base + rise),
        (tumble * 12, -tumble * 16, angle + tumble * 15),
        scale,
    )
