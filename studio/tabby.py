"""Tabby model. Build one mesh rig, then update the pose in absolute time."""

from math import sin, tau, pi, radians
import bpy
import numpy as np
from .geometry import (
    mat,
    vmat,
    group,
    add,
    ell,
    line,
    grids,
    sweep,
    mobj,
    meshset,
    bez,
    rgb,
)


def lerp(a, b, u):
    return a * (1 - u) + b * u


def color(h):
    return np.array(rgb(h), dtype=np.float32)


def blend(a, b, m):
    return a + (b - a) * np.clip(m, 0.0, 1.0)[..., None]


def fac(x):
    return np.clip(x, 0.0, 1.0)


def build():
    """Return a callable controlling head, pupils, eyelids, limbs, ears and coat."""
    ginger = "90705a"
    snow = "efe4d3"
    orange = mat("Agouti", ginger, 0.74, fuzz=0.28)
    cream = mat("Cream", snow, 0.68, fuzz=0.28)
    fur = vmat("Banding", 0.25)
    strand = vmat("Overcoat", 0.245, 0.64)
    pecan = mat("Lid", "211611", 0.46)
    rootblack = mat("Root", "4e352c", 0.59)
    whisk = mat("Guard hairs", "ecded0", 0.54, glow=0.09)
    rose = mat("Nose leather", "995746", 0.46)
    body = group("Spine")
    head = group("Head")
    rng = np.random.default_rng(731)

    def unit(v):
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1.0e-7)

    def layer(name, par, vs, shade):
        pts = np.ascontiguousarray(vs, dtype="f").reshape(-1, 3)
        count = len(pts)
        mesh = bpy.data.meshes.new(name)
        mesh.vertices.add(count)
        mesh.vertices.foreach_set("co", pts.ravel())
        mesh.loops.add(count)
        mesh.loops.foreach_set("vertex_index", np.arange(count, dtype="i"))
        mesh.polygons.add(count // 3)
        mesh.polygons.foreach_set("loop_start", np.arange(0, count, 3, dtype="i"))
        mesh.update(calc_edges=True)
        mesh.materials.append(strand)
        tint = mesh.color_attributes.new(
            name="Tint", type="FLOAT_COLOR", domain="POINT"
        )
        data = np.ones((count, 4), dtype="f")
        data[:, :3] = np.asarray(shade).reshape(-1, 3)
        tint.data.foreach_set("color", data.ravel())
        ob = add(name, mesh, par)
        ob.visible_shadow = False
        return ob

    def nap(name, par, p, n, d, sh, length, wd=0.0029, fluff=0.38, scatter=0.19):
        norm = unit(n)
        L = len(p)
        comb = unit(d - norm * (d * norm).sum(axis=1, keepdims=True))
        tang = unit(np.cross(comb, norm))
        strand_length = np.asarray(length).reshape(-1, 1) * rng.uniform(
            0.54, 1.31, (L, 1)
        )
        tangling = rng.normal(0.0, scatter, (L, 1))
        rad = wd * rng.uniform(0.37, 1.13, (L, 1))
        root = p - norm * np.minimum(0.0041, strand_length * 0.083)
        tip = p + strand_length * (
            norm * (fluff + 0.082 * rng.normal(size=(L, 1)))
            + comb * 0.887
            + tang * tangling
        )
        vs = np.stack([root - rad * tang, root + rad * tang, tip], axis=1)
        lightness = rng.lognormal(-0.095, 0.379, (L, 1))
        lightness *= np.where(rng.random((L, 1)) < 0.119, 0.345, 1.0)
        tone = sh * lightness
        return layer(
            name,
            par,
            vs,
            np.stack(
                [tone * 0.66, tone * 0.68, tone * rng.uniform(1.06, 1.81, (L, 1))],
                axis=1,
            ),
        )

    def coords(n, r):
        theta, z = np.meshgrid(
            np.arange(n) * tau / n, np.linspace(-pi / 2 + 0.00001, pi / 2 - 0.00001, r)
        )
        return (theta.ravel() + pi) % tau - pi, np.sin(z.ravel())

    def radii(z):
        r = np.maximum(0.0, 1.0 - np.abs(z) ** 2.36) ** 0.477
        return 0.76 * r * (
            1
            + 0.043 * np.exp(-(((z + 0.273) / 0.51) ** 2))
            - 0.032 * z
            - 0.058 * fac((-z - 0.413) / 0.536)
        ), 0.688 * r * (1.0 - 0.04 * z)

    def ga(x, c, d):
        return np.exp(-(((x - c) / d) ** 2))

    def surface(x, h):
        x = np.abs(x)
        z = h / 0.685
        rx, ry = radii(z)
        base = -ry * np.sqrt(
            np.maximum(0.0, 1.0 - (x / np.maximum(rx, 0.000001)) ** 2)
        ) - 0.104 * fac(-z)
        # Frontal plane, nasal bridge, malar arch, orbital sockets and whisker pads.
        nasal = 0.093 * ga(x, 0, 0.156) * ga(h, -0.177, 0.235)
        muzzle = 0.205 * ga(x, 0.129, 0.244) * ga(h, -0.349, 0.157)
        jaw = 0.236 * ga(x, 0.0, 0.271) * ga(h, -0.485, 0.161)
        cheek = 0.079 * ga(x, 0.528, 0.264) * ga(h, -0.134, 0.221)
        eyes = 0.033 * ga(x, 0.305, 0.174) * ga(h, 0.062, 0.12)
        brow = 0.043 * ga(x, 0.298, 0.212) * ga(h, 0.213, 0.121)
        return base - nasal - muzzle - jaw - cheek + eyes - brow

    def facepoint(a, z):
        rx, ry = radii(z)
        x = rx * np.sin(a)
        y = -ry * np.cos(a)
        h = z * 0.685
        y = np.where(np.cos(a) > 0.0, lerp(y, surface(x, h), fac(np.cos(a) * 4)), y)
        return np.stack((x, y, h), axis=1)

    def facepaint(a, z):
        x, y, h = facepoint(a, z).T
        a = np.abs(a)
        x = np.abs(x)
        front = fac((1.67 - a) / 0.53)
        w = (
            0.0115 * np.cos(46 * x + 28 * h + np.sin(h * 65))
            + 0.009 * np.cos(28 * x - 57 * h)
            + 0.003 * np.sin(101 * h + 77 * x)
        )
        h = h + w
        x = x + w * 0.6
        warm = blend(
            color("785d46"),
            color("ba9b78"),
            fac(0.45 - h * 0.751 + 0.112 * np.sin(13 * x + 4 * h)),
        )
        # Rich umber ticks and chevrons above the eyes
        tabby = np.maximum.reduce(
            [
                0.046
                - np.abs(x - 0.024 * np.cos(9 * h))
                - 0.123 * fac((0.493 - h) / 0.198),
                0.04
                - np.abs(x - (0.104 + 0.042 * np.sin(h * 13)))
                - 0.075 * fac((0.341 - h) / 0.225),
                0.05
                - np.abs(x - (0.115 + 0.268 * h + 0.044 * np.sin(15 * h)))
                - 0.085 * fac((0.374 - h) / 0.166),
                0.056
                - np.abs(x - (0.438 - 0.17 * h + 0.056 * np.sin(12 * h)))
                - 0.13 * fac((0.463 - h) / 0.196),
                0.047 - np.abs(x - 0.561 + 0.21 * h) - 0.15 * fac((0.533 - h) / 0.178),
            ]
        )
        mask = fac((tabby + 0.021) * 22) * fac((h - 0.131) * 11)
        stripes = np.maximum.reduce(
            [
                0.048
                - np.abs(h - 0.118 - 0.208 * (a - 0.65) - 0.052 * np.sin(a * 5))
                - 0.132 * fac((1.04 - a) / 0.44),
                0.049
                - np.abs(h + 0.069 - 0.093 * (a - 0.6) - 0.044 * np.sin(a * 4.7))
                - 0.119 * fac((0.802 - a) / 0.31),
                0.036
                - np.abs(h + 0.241 - 0.103 * (a - 1.0) - 0.042 * np.sin(4.25 * a))
                - 0.108 * fac((0.912 - a) / 0.435),
                0.024
                - np.abs(h + 0.336 - 0.046 * (a - 1.0))
                - 0.092 * fac((1.29 - a) / 0.56),
            ]
        )
        mask = np.maximum(mask, fac((stripes + 0.017) * 28))
        warm = blend(warm, color("392c23"), mask * 0.96)
        # Pale mascara and sharp dark lines on the outer canthi.
        dist = np.hypot((x - 0.302) / 0.173, (h - 0.052 - 0.167 * (x - 0.31)) / 0.143)
        warm = blend(warm, color("efd9b1"), ga(dist, 1.025, 0.315) * front * 0.96)
        eyeliner = np.maximum(
            fac((1.048 - dist) * 6),
            fac((0.038 - np.abs(h - 0.067 - 0.312 * (x - 0.467))) * 33)
            * fac((x - 0.401) * 18)
            * fac((0.756 - x) * 15),
        )
        warm = blend(warm, color("1d1612"), eyeliner * front)
        warm = blend(
            warm,
            color("4a3021"),
            ga(h, -0.055 - 0.66 * (x - 0.174), 0.034)
            * front
            * ga(x, 0.233, 0.174)
            * 0.7,
        )
        warm = blend(
            warm, color("deb387"), ga(x, 0.0, 0.137) * ga(h, -0.096, 0.199) * front
        )
        milk = fac(
            (-0.228 - h + 0.057 * ga(x, 0.142, 0.108) + 0.03 * ga(x, 0.468, 0.19))
            / 0.074
        ) * fac((1.255 - a) * 4)
        warm = blend(warm, color("f4ecdf"), milk)
        return warm

    def headbase():
        n, r = 498, 230
        a, z = coords(n, r)
        p = facepoint(a, z)
        sh = facepaint(a, z)
        mobj("Skull and muzzle", p.tolist(), grids(n, r), fur, head, sh * 0.985)
        a = rng.uniform(-pi, pi, 165000)
        z = rng.uniform(-0.991, 0.999, len(a))
        p = facepoint(a, z)
        x, y, h = p.T
        keep = (np.abs(a) < 1.866) | (
            (np.abs(a) < 2.484) & (rng.random(len(a)) < 0.395)
        )
        keep &= y < 0.62
        a, z = a[keep], z[keep]
        p = facepoint(a, z)
        x, y, h = p.T
        normal = unit(
            np.cross(facepoint(a + 0.001, z) - p, facepoint(a, z + 0.0004) - p)
        )
        # Fur radiates from the bridge of the nose in short fine tracks.
        side = np.sign(x)
        d = np.stack(
            [
                side * (0.17 + np.abs(x) + 0.26 * ga(h, -0.192, 0.224))
                + 0.09 * np.sin(19 * h + 11 * x),
                np.ones_like(x) * 0.83,
                0.72 * np.tanh(5 * (h + 0.118))
                - 0.273 * np.abs(a)
                + 0.36 * ga(x, 0, 0.154)
                + 0.087 * np.sin(22 * x + 14 * h),
            ],
            axis=1,
        )
        ln = (
            0.019
            + 0.050 * fac((np.abs(a) - 0.58) * 1.36)
            + 0.038 * ga(h, -0.18, 0.23) * fac((np.abs(a) - 0.756) * 3)
        )
        ln *= 1.0 - 0.4 * ga(x, 0, 0.237) * ga(h, -0.2, 0.24)
        ln *= 1.0 - 0.655 * ga(np.abs(x), 0.312, 0.157) * ga(h, 0.022, 0.128)
        nap("Tabby fur", head, p, normal, d, facepaint(a, z), ln, 0.00257, 0.404, 0.189)
        keep = (np.abs(a) < 1.03) & (h < 0.4)
        nap(
            "Fine down",
            head,
            p[keep],
            normal[keep],
            d[keep],
            facepaint(a[keep], z[keep]),
            ln[keep] * 0.735,
            0.00214,
            0.41,
            0.25,
        )

    headbase()
    ears = []
    eyes = []

    def ear(side):
        e = group("Pinna", head, (side * 0.421, 0.003, 0.41))
        ears.append((e, side))
        n = 78
        rows = 58

        def shell(a, v):
            w = (1.0 - v**1.74) ** 0.5
            x = side * (0.277 * v + 0.336 * np.sin(a) * w * (1 - 0.088 * v))
            h = v * 0.899 - 0.25 + 0.045 * np.sin(a) * (1.0 - v)
            y = 0.115 * v - 0.21 * w * np.cos(a) + 0.061 * np.sin(a) - 0.125
            y += 0.184 * ga(a, 0, 0.91) * (1.0 - v**3) - 0.042 * ga(a, -1.132, 0.245)
            return np.stack([x, y, h], axis=1)

        def earpaint(a, v):
            c = blend(
                color("a17e62"),
                color("34251d"),
                fac((v - 0.641) * 3.8 + np.sin(4 * a) * 0.143),
            )
            c = blend(
                c, color("b87668"), fac((1.23 - np.abs(a)) * 5) * fac((0.946 - v) * 16)
            )
            return blend(c, color("e6c29e"), ga(np.abs(a), 1.211, 0.22) * 0.845)

        a, v = np.meshgrid(np.arange(n) * tau / n, np.linspace(0.0, 0.99999, rows))
        a = (a.ravel() + pi) % tau - pi
        v = v.ravel()
        f = grids(n, rows)
        if side < 0:
            f = [tuple(reversed(face)) for face in f]
        mobj("Auricle", shell(a, v).tolist(), f, fur, e, earpaint(a, v))
        a = rng.uniform(-pi, pi, 19600)
        v = rng.uniform(0.012, 0.998, len(a))
        p = shell(a, v)
        norm = unit(np.cross(shell(a + 0.001, v) - p, shell(a, v + 0.001) - p)) * side
        comb = np.array([0.24 * side, 0.03, 1.0]) + np.zeros_like(p)
        nap(
            "Satin ear",
            e,
            p,
            norm,
            comb,
            earpaint(a, v),
            0.026 + 0.012 * fac(np.abs(a) - 0.63),
            0.00237,
            0.41,
            0.362,
        )
        u = rng.uniform(-1.0, 1.0, 3100)
        a = np.sign(u) * rng.normal(1.176, 0.197, len(u))
        v = rng.uniform(0.104, 0.86, len(u))
        p = shell(a, v)
        norm = np.zeros_like(p) + np.array([0, -1.0, 0.05])
        d = np.stack(
            [
                -np.sign(u) * side * rng.uniform(0.38, 0.964, len(u)),
                np.full_like(u, -0.24),
                rng.uniform(0.6, 1.23, len(u)),
            ],
            axis=1,
        )
        sh = blend(color("ad7855"), color(snow), rng.uniform(0.18, 0.98, len(u)))
        nap(
            "Furnishings",
            e,
            p,
            norm,
            d,
            sh,
            0.026 + 0.139 * (1.0 - v),
            0.00165,
            0.47,
            0.19,
        )

    def polyuv(name, sz, cols):
        im = bpy.data.images.new(name, width=sz, height=sz, float_buffer=True)
        im.colorspace_settings.name = "Non-Color"
        rgba = np.ones((sz, sz, 4), dtype=np.float32)
        rgba[:, :, :3] = cols
        im.pixels.foreach_set(rgba.ravel())
        im.update()
        return im

    def irispaint():
        sz = 768
        v = np.linspace(-1.7, 1.7, sz, dtype=np.float32)
        x, z = np.meshgrid(v, v)
        r = np.sqrt(x * x + z * z)
        a = np.arctan2(z, x)
        fibers = (
            np.sin(115 * a + 3 * r + 2 * np.cos(a * 18))
            + np.sin(69 * a + 11 * r)
            + np.cos(217 * a + 11 * r)
            + np.cos(41 * a + 24 * r)
            + np.sin(355 * a + 23 * r)
        )
        iris = blend(
            color("5f542e"), color("ccd286"), fac(0.57 - z * 0.53 + 0.123 * fibers)
        )
        iris = blend(iris, color("e5ab43"), fac((0.727 - r) * 4) * 0.354)
        iris = blend(iris, color("2b241a"), fac((r - 0.821) * 6))
        pupil = np.hypot(x / 0.359, z / 0.686)
        ink = blend(color("050709"), color("1a2427"), fac(z * 0.93 + 0.013))
        result = blend(iris, ink, fac((1.0 - pupil) * 56))
        # Subtle speculars from the multi-pane window.
        q = x + 0.288 + 0.044 * z
        sheen = (
            fac((0.143 - np.abs(q)) * 174)
            * fac((0.159 - np.abs(z - 0.383 + q * 0.195)) * 111)
            * fac((np.abs(q) - 0.011) * 137)
        )
        result = blend(result, np.array([1.0, 1.17, 1.24]), sheen * 0.474)
        result = blend(
            result, np.array([1.7, 1.63, 1.49]), ga(x, 0.26, 0.036) * ga(z, 0.28, 0.051)
        )
        result *= np.clip(1.0 - 0.54 * fac((z - 0.367) * 2.1), 0.4, 1.0)[..., None]
        result = blend(result, color("100e08"), fac((r - 0.824) * 5.21))
        result *= np.clip(1.0 - 0.51 * fac((z - 0.262) * 1.76), 0.42, 1.0)[..., None]
        m = mat("Cornea", "211911", 0.189)
        tr = m.node_tree
        bs = tr.nodes.get("Principled BSDF")
        bs.inputs["Specular IOR Level"].default_value = 0.163
        tx = tr.nodes.new("ShaderNodeTexImage")
        tx.image = polyuv("Iris paint", sz, result)
        tx.extension = "EXTEND"
        tr.links.new(tx.outputs[0], bs.inputs["Base Color"])
        tr.links.new(tx.outputs[0], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = 0.073
        return m

    eyemat = irispaint()
    nrad = 96
    nrings = 26
    ang, rad = np.meshgrid(
        np.arange(nrad) * tau / nrad, np.linspace(1.0, 0.00001, nrings)
    )
    ux = (np.cos(ang) * rad).ravel()
    uz = (np.sin(ang) * rad).ravel()
    rr = rad.ravel()

    def eye_pos(side, xx, zz, rad, opening):
        x = side * 0.312 + xx * 0.143
        z = (
            0.022
            + 0.115 * zz * opening * (1.0 - 0.203 * xx**2)
            + (1.0 - opening) * (0.013 - 0.023 * xx**2)
            + 0.021 * side * xx
        )
        y = surface(x, z) - 0.015 - 0.045 * (1 - rad**2) * opening
        return np.stack((x, y, z), axis=1)

    def make_eye(side):
        vs = eye_pos(side, ux, uz, rr, 1.0)
        o = mobj("Emerald iris", vs.tolist(), grids(nrad, nrings), eyemat, head)
        o.data.uv_layers.new()
        idx = np.empty(len(o.data.loops), dtype=np.int32)
        o.data.loops.foreach_get("vertex_index", idx)
        eyelids = []
        for top in (1, -1):
            a = np.linspace(-0.135, pi + 0.135, 47)
            xx = np.cos(a)
            zz = top * np.sin(a)
            pts = eye_pos(side, xx, zz, 1.0, 1.0)
            r = (0.006 if top == 1 else 0.0035) * np.maximum(
                0.015, np.sin(np.linspace(0, pi, len(a)))
            ) ** 0.52 + 0.003
            border = line("Kohl", head, pts, r, pecan, 10)
            eyelids.append((border, r, xx, zz))
        eyes.append((o, idx, eyelids, side))

    def gaze(dx, dz, opening):
        for o, idx, lids, side in eyes:
            open_ = max(0.006, opening)
            vs = eye_pos(side, ux, uz, rr, open_)
            meshset(o, vs)
            uvs = np.stack(
                (
                    0.5 + (ux * 0.942 - dx * 0.692 + side * 0.011) / 3.30,
                    0.5 + ((vs[:, 2] - 0.022) / 0.150 - dz * 0.92 - 0.051) / 3.3,
                ),
                axis=1,
            )
            o.data.uv_layers[0].data.foreach_set(
                "uv", uvs[idx].astype(np.float32).ravel()
            )
            o.hide_render = opening < 0.025
            for ob, r, xx, zz in lids:
                verts = eye_pos(side, xx, zz, 1.0, open_)
                verts[:, 1] -= 0.0047
                meshset(ob, sweep(verts, r, 10))

    for side in (-1, 1):
        ear(side)
        make_eye(side)
        for j in range(3):
            for k in range(4):
                x = 0.122 + k * 0.045 + j * 0.012
                z = -0.319 - j * 0.028 + 0.012 * k
                ell(
                    "Whisker follicle",
                    head,
                    (x * side, surface(x, z) - 0.007, z),
                    (0.008, 0.007, 0.0051),
                    rootblack,
                    n=10,
                )
        for j in range(13):
            x = 0.157 + rng.uniform(0, 0.114)
            z = -0.311 - j * 0.0065 + rng.uniform(-0.018, 0.018)
            pt = bez(
                (side * x, surface(x, z) - 0.004, z),
                (side * (0.54 + 0.012 * j), -1.128, z + 0.116 - j * 0.007),
                (side * (0.857 + 0.016 * j), -0.96, z + 0.201 - j * 0.024),
                (
                    side * rng.uniform(0.838, 1.379),
                    rng.uniform(-0.977, -0.526),
                    z + 0.165 - j * 0.042 + rng.uniform(-0.063, 0.062),
                ),
                21,
            )
            line("Vibrissa", head, pt, np.linspace(0.0036, 0.00022, 21), whisk, 6)
        for j in range(3):
            x = 0.256 + j * 0.027
            z = 0.253 + rng.uniform(-0.03, 0.023)
            pt = bez(
                (side * x, surface(x, z) - 0.009, z),
                (side * 0.459, -0.763, 0.453),
                (side * (0.5 + 0.038 * j), -0.643, 0.578),
                (side * (0.57 + 0.041 * j), -0.53, 0.589 - 0.047 * j),
                16,
            )
            line("Brow vibrissa", head, pt, np.linspace(0.0028, 0.00015, 16), whisk, 5)
        pts = []
        for u in np.linspace(0.001, 1, 30):
            x = 0.196 * u
            z = -0.438 - 0.013 * sin(pi * u) - 0.011 * u**3
            pts.append((side * x, surface(x, z) - 0.009, z))
        line(
            "Mouth",
            head,
            pts,
            0.001 + 0.0025 * np.sin(np.linspace(0.1, pi, 30)) ** 0.51,
            pecan,
            8,
        )
        x = 0.064 * side
        ell(
            "Nostril",
            head,
            (x, surface(0.0, -0.292) - 0.064, -0.301),
            (0.026, 0.012, 0.015),
            pecan,
            rot=(0, 0.48 * side, 0.076 * side),
            n=20,
        )
    nose = ell(
        "Nose",
        head,
        (0.0, surface(0.0, -0.288) - 0.021, -0.298),
        (0.111, 0.048, 0.069),
        rose,
        n=42,
    )
    for v in nose.data.vertices:
        v.co.x *= 0.86 + 0.48 * v.co.z
    line(
        "Philtrum",
        head,
        [(0.0, surface(0.0, z) - 0.011, z) for z in np.linspace(-0.349, -0.449, 21)],
        0.0035,
        rootblack,
        8,
    )

    def furryell(name, par, pos, r, m, shade, num, strand_length):
        o = ell(name, par, pos, r, m, n=44)
        a = rng.uniform(0, tau, num)
        z = rng.uniform(-0.997, 0.997, num)
        u = np.sqrt(1.0 - z * z)
        norm = np.stack((u * np.cos(a), u * np.sin(a), z), axis=1)
        p = np.array(pos) + np.array(r) * norm
        d = np.zeros_like(p) + [0.06, 0.43, -1.0]
        sh = shade + np.zeros_like(p)
        if name == "Haunch":
            striped = fac(
                0.41
                + 0.8
                * np.cos(
                    17.43 * p[:, 2] + 2.666 * np.sin(p[:, 0] * 6.55) + 2.1 * p[:, 1]
                )
            )
            sh = blend(color("80634d"), color("322723"), striped * 0.824)
            sh *= rng.uniform(0.643, 1.36, (len(p), 1))
        nap("Nap", par, p, norm, d, sh, strand_length, 0.0032, 0.436, 0.23)
        return o

    def torso():
        def points(a, z):
            q = np.sqrt(np.maximum(0, 1.0 - z * z))
            # wide chest and rounded haunches, tapering to a distinct neck
            w = 0.775 * (1.0 - 0.207 * z - 0.078 * np.cos(z * 4.0)) * q**0.928
            x = w * np.sin(a) + 0.123 * z
            y = -0.718 * q * (1.0 - 0.235 * z) * np.cos(a) + 0.184 - 0.402 * z
            h = 1.184 + 1.231 * z
            return np.stack([x, y, h], axis=1)

        def coat(a, z):
            x, y, h = points(a, z).T
            f = np.abs(a) + 0.017 * np.cos(h * 58 + x * 22)
            shade = blend(
                color("75604a"),
                color("a68e72"),
                fac(np.sin(h * 9 + f * 3) * 0.46 + 0.53),
            )
            pattern = fac(
                (
                    np.cos(
                        18 * h
                        + 1.246 * np.sin(3.25 * f)
                        + 0.393 * np.sin(6 * f + 3 * h)
                    )
                    - 0.16
                )
                * 2.94
            )
            sh = blend(shade, color("342520"), pattern * 0.943)
            sh = blend(
                sh, color("ede3d1"), fac((0.531 + 0.136 * np.sin(h * 6.6) - f) * 6.75)
            )
            return sh

        n, r = 176, 133
        a, z = coords(n, r)
        p = points(a, z)
        mobj("Chest", p.tolist(), grids(n, r), fur, body, coat(a, z) * 0.834)
        a = rng.uniform(-2.333, 2.333, 94700)
        z = rng.uniform(-0.97, 0.996, len(a))
        p = points(a, z)
        normal = unit(np.cross(points(a + 0.003, z) - p, points(a, z + 0.0001) - p))
        d = np.zeros_like(p) + [0, 0.375, -1.0]
        d[:, 0] = p[:, 0] * 0.503
        nap(
            "Ruff",
            body,
            p,
            normal,
            d,
            coat(a, z),
            0.081 + 0.043 * ga(z, 0.28, 0.34),
            0.00397,
            0.56,
            0.191,
        )
        for side in (-1, 1):
            furryell(
                "Haunch",
                body,
                (side * 0.466, 0.402, 0.525),
                (0.419, 0.654, 0.576),
                orange,
                color(ginger),
                22300,
                0.079,
            )
            furryell(
                "Hind paw",
                body,
                (side * 0.586, -0.11, 0.137),
                (0.202, 0.331, 0.143),
                cream,
                color(snow),
                4000,
                0.031,
            )

    torso()

    def tailpts(t):
        a = sin(1.79 * t) + 0.31 * sin(3.09 * t + 0.6)
        b = sin(1.79 * t - 0.81)
        base = bez(
            (-0.37, 0.51, 0.38),
            (-1.096, 0.819, 0.116),
            (-1.39, 0.248, 0.155),
            (-1.655 + 0.062 * b, 0.168, 0.166 + 0.013 * a),
            34,
        )
        mid = base[-1]
        tip = bez(
            mid,
            mid + (mid - base[-2]) * 19,
            (-2.195 + 0.088 * a, -0.14, 0.155 + 0.016 * b),
            (-2.286 + 0.089 * a, -0.554 + 0.197 * b, 0.157 + 0.027 * b),
            43,
        )
        return np.vstack((base, tip[1:]))

    tn = 26
    tail0 = tailpts(0)
    tu = np.linspace(0.0, 1.0, len(tail0))
    tw = (0.168 - 0.029 * tu) * np.sqrt(
        1.0 - np.clip((tu - 0.89) / 0.11, 0.0, 0.9998) ** 2
    )
    tc = blend(
        color(ginger), color("2f261e"), fac((np.cos(tu * 15 * pi) - 0.143) * 1.9)
    )
    tc = blend(tc, color("2c211a"), fac((tu - 0.906) * 18))
    tail = mobj(
        "Tail",
        sweep(tail0, tw, tn).tolist(),
        grids(tn, len(tu)),
        fur,
        body,
        np.repeat(tc, tn, axis=0),
    )

    def coatband(u, theta):
        a = np.cos(
            (u - 0.456) * tau * 5.95
            + 0.824 * np.cos(theta * 1.85)
            + 0.183 * np.sin(13 * theta + 22 * u)
        )
        shade = blend(
            color("947660"),
            color("342819"),
            0.9 * fac((a - 0.06) * 2.4) * fac((u - 0.126) * 32.0),
        )
        shade = blend(shade, color("d0bda4"), fac(np.cos(theta + pi) * 0.57 - 0.183))
        return blend(
            shade, color("ebe1d5"), fac((u - 0.789 - 0.033 * np.cos(theta * 3.16)) * 26)
        )

    class Pelage:
        def __init__(self, par, n, num, mode):
            self.n = n
            self.num = num
            self.u = rng.uniform(0.059, 0.962, num)
            self.a = rng.uniform(0, tau, num)
            if mode == "leg":
                shade = coatband(self.u, self.a)
                self.strand_length = rng.uniform(0.029, 0.079, (num, 1)) * (
                    1.0 - 0.414 * self.u[:, None]
                )
            else:
                shade = tc[np.int32(self.u * (len(tc) - 1))]
                self.strand_length = rng.uniform(0.039, 0.085, (num, 1))
            self.f = rng.normal(0.0, 0.22, (num, 1))
            self.w = rng.uniform(0.00157, 0.00406, (num, 1))
            tone = shade * rng.lognormal(-0.07, 0.47, (num, 1))
            self.ob = layer(
                "Short coat",
                par,
                np.zeros((num * 3, 3)),
                np.stack([tone * 0.62, tone * 0.635, tone * 1.43], axis=1),
            )

        def set(self, ring, pts):
            q = ring.reshape(len(pts), self.n, 3)
            u = self.u * (len(pts) - 1)
            a = self.a * self.n / tau
            ix = np.int32(u)
            j = np.int32(a)
            jt = (j + 1) % self.n
            fu = (u - ix)[:, None]
            fa = (a - j)[:, None]
            p = lerp(
                lerp(q[ix, j], q[ix, jt], fa), lerp(q[ix + 1, j], q[ix + 1, jt], fa), fu
            )
            norm = unit(p - lerp(pts[ix], pts[ix + 1], fu))
            d = unit(pts[ix + 1] - pts[ix])
            tangent = unit(np.cross(d, norm))
            root = p - 0.00155 * norm
            tip = p + self.strand_length * (norm * 0.39 + d * 0.84 + tangent * self.f)
            meshset(
                self.ob,
                np.stack(
                    [root - tangent * self.w, root + tangent * self.w, tip], axis=1
                ),
            )

    tailnap = Pelage(body, tn, 12919, "tail")

    class Arm:
        def __init__(self, side):
            self.side = side
            self.n = 28
            u = self.u = np.linspace(0.0, 1.0, 60)
            self.w = 0.241 - 0.099 * np.sin(pi * u * 0.726) + 0.015 * ga(u, 0.192, 0.19)
            self.w *= 1.0 - 0.99 * fac((0.315 - u) / 0.315) ** 2
            self.w *= np.sqrt(1.0 - 0.999 * fac((u - 0.889) / 0.111) ** 2)
            self.hair = Pelage(None, self.n, 15000, "leg")
            shading = coatband(
                np.repeat(u, self.n), np.tile(np.arange(self.n) * tau / self.n, len(u))
            )
            self.arm = mobj(
                "Front leg",
                np.zeros((len(u) * self.n, 3)).tolist(),
                grids(self.n, len(u)),
                fur,
                None,
                shading * 0.838,
            )
            paw = self.paw = group("Paw")
            furryell(
                "Metacarpal",
                paw,
                (0.0, 0.023, -0.002),
                (0.205, 0.234, 0.164),
                cream,
                color(snow),
                7600,
                0.044,
            )
            for i in (-1.5, -0.5, 0.5, 1.5):
                furryell(
                    "Toe",
                    paw,
                    (i * 0.093, -0.17 + 0.032 * abs(i), -0.045),
                    (0.077, 0.134, 0.122 - 0.014 * abs(i)),
                    cream,
                    color(snow),
                    1400,
                    0.019,
                )

        def move(self, start, end, extended, lift):
            self.paw.location = end
            self.paw.rotation_euler = (
                0.12 * lift,
                0.0,
                self.side * 0.098 + extended * 0.46,
            )
            a = np.array(start)
            d = np.array(end) + np.array(
                [-0.051 * extended, 0.047 * (1.0 - extended), 0.022]
            )
            b = a + np.array([0.041 * self.side, 0.036, -0.617 + extended * 0.118])
            e = d + np.array(
                [-0.16 * extended, 0.31, 0.04 * extended + 0.40 * (1.0 - extended)]
            )
            vs = bez(a, b, e, d, len(self.u))
            ring = sweep(vs, self.w, self.n)
            meshset(self.arm, ring)
            self.hair.set(ring, vs)

    left = Arm(-1)
    right = Arm(1)

    def pose(
        t,
        *,
        yaw=0,
        pitch=0,
        tilt=0,
        lean=0,
        look=(0, 0),
        eyes_open=1,
        paw=(0.29, -0.71, 0.166),
        reach=0,
        ear=0,
        nod=0,
        offset=0,
    ):
        """Angles are in degrees. The active paw is on the viewer's right."""
        breath = sin(t * 3.65)
        bx = -0.126 + offset + 0.14 * lean
        by = 0.16 - 0.15 * lean
        body.location = (bx, by, 0)
        body.rotation_euler.z = 0.055 + 0.14 * lean
        body.scale = (0.954, 1, 1 + 0.012 * breath - 0.12 * lean)
        pts = tailpts(t)
        ring = sweep(pts, tw, tn)
        meshset(tail, ring)
        tailnap.set(ring, pts)
        head.location = (
            bx + 0.105 + 0.09 * lean + 0.016 * sin(3.1 * t),
            -0.236 - 0.35 * lean,
            2.335 + 0.017 * breath - 0.4 * lean + nod,
        )
        head.scale = (1.008, 0.96, 0.99)
        head.rotation_euler = tuple(map(radians, (pitch, tilt, yaw)))
        for e, side in ears:
            e.rotation_euler = (
                radians(-3 + 2 * sin(2 * t + side) + 9 * ear),
                side * radians(2 * sin(2.14 * t + side) + 12 * ear),
                side * (-0.152 + 0.073 * sin(2 * t + side) + 0.12 * ear),
            )
        gaze(*look, eyes_open)
        left.move(
            (bx - 0.308, by - 0.35, 1.43), (-0.498 + offset, -0.76, 0.166), 0.0, 0.0
        )
        right.move(
            (bx + 0.379, by - 0.257, 1.49 - lean * 0.19), paw, reach, reach * 0.36
        )

    return pose
