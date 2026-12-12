def kitchen():
    import bpy
    import math
    import random
    from mathutils import Vector

    rng = random.Random(31)
    materials = {}
    batches = {}

    def pigment(name, hex_color, roughness=0.56, glow=0, metal=0):
        values = [int(hex_color[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        c = tuple(
            (v / 12.92 if v < 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in values
        ) + (1,)
        mat = bpy.data.materials.new("Kitchen · " + name)
        mat.diffuse_color = c
        mat.use_nodes = True
        surface = mat.node_tree.nodes.get("Principled BSDF")
        surface.inputs["Base Color"].default_value = c
        surface.inputs["Roughness"].default_value = roughness
        surface.inputs["Metallic"].default_value = metal
        if glow:
            surface.inputs["Emission Color"].default_value = c
            surface.inputs["Emission Strength"].default_value = glow
        materials[name] = mat
        return name

    plaster = pigment("sage limewash", "AAB2A5")
    tile = pigment("porcelain backsplash", "DCDDD3", 0.38)
    grout = pigment("warm grout", "BABAB0")
    oak = pigment("oiled honey oak", "AA8664")
    woodedge = pigment("shelf nosing", "C4A482")
    stone = pigment("limestone", "C8C9BF")
    sage = pigment("cabinet front", "6F847F")
    inset = pigment("cabinet inset", "617872")
    bronze = pigment("antique brass", "A88A63", 0.37, metal=0.48)
    porcelain = pigment("oat milk glaze", "DDD4C6", 0.24)
    shell = pigment("ivory enamel", "E3E4DA", 0.40)
    coral = pigment("clay glaze", "A77863", 0.34)
    olive = pigment("herb leaf", "637C52")
    lightleaf = pigment("new herb leaf", "81936A")
    sky = pigment("hazy sky", "DEE8EA", 0.65, 1.18)
    garden = [
        pigment("garden " + str(i), c, 0.65, 0.43)
        for i, c in enumerate(["B3C7A5", "829E82", "9BAE93", "CBD8AB"])
    ]
    linen = pigment("bleached flax", "EBE7DA", 0.85, 0.06)
    teal = pigment("mist glaze", "9AAEAB", 0.31)

    fabric = pigment("washed linen", "D0CCC0", 0.9)
    thread = pigment("tea towel thread", "758881", 0.9)
    bark = pigment("olive bark", "7A7C68", 0.78)
    paper = pigment("book block", "CBC1AC", 0.82)
    bookcloth = [
        pigment("cloth binding " + str(i), c, 0.79)
        for i, c in enumerate(["6D827D", "A57969", "B3A384"])
    ]

    def variation(key, frequency, strength, grain=None):
        nt = materials[key].node_tree
        shader = nt.nodes.get("Principled BSDF")
        tex = nt.nodes.new("ShaderNodeTexCoord")
        vec = tex.outputs["Object"]
        if grain:
            mult = nt.nodes.new("ShaderNodeVectorMath")
            mult.operation = "MULTIPLY"
            nt.links.new(vec, mult.inputs[0])
            mult.inputs[1].default_value = grain
            vec = mult.outputs[0]
        noise = nt.nodes.new("ShaderNodeTexNoise")
        nt.links.new(vec, noise.inputs["Vector"])
        noise.inputs["Scale"].default_value = frequency
        noise.inputs["Detail"].default_value = 3.0
        noise.inputs["Roughness"].default_value = 0.62
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        base = tuple(shader.inputs["Base Color"].default_value)
        for element, pct, fac in zip(
            ramp.color_ramp.elements, (0.18, 0.84), (1 - strength, 1 + strength)
        ):
            element.position = pct
            element.color = tuple(min(1.0, comp * fac) for comp in base[:3]) + (1,)
        nt.links.new(noise.outputs["Fac"], ramp.inputs[0])
        nt.links.new(ramp.outputs[0], shader.inputs["Base Color"])

    variation(plaster, 2.1, 0.115)
    variation(oak, 3.2, 0.3, (0.35, 4.5, 7.1))
    variation(woodedge, 3.2, 0.27, (0.35, 4.5, 7.1))
    variation(stone, 7.0, 0.095)
    variation(coral, 5.0, 0.17)
    variation(linen, 32.0, 0.1)
    variation(fabric, 15.0, 0.115)
    for key in garden:
        variation(key, 3.8, 0.27)

    def mesh(key, verts, faces, bevel=0, smooth=True):
        batch = batches.setdefault((key, bevel, smooth), ([], []))
        offset = len(batch[0])
        batch[0].extend(verts)
        batch[1].extend([tuple(offset + i for i in f) for f in faces])

    def block(key, center, dims, bevel=0.018):
        x, y, z = center
        dx, dy, dz = (d * 0.5 for d in dims)
        mesh(
            key,
            [
                (x + i * dx, y + j * dy, z + k * dz)
                for k in (-1, 1)
                for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ],
            [
                (3, 2, 1, 0),
                (4, 5, 6, 7),
                (0, 1, 5, 4),
                (1, 2, 6, 5),
                (2, 3, 7, 6),
                (3, 0, 4, 7),
            ],
            bevel,
            False,
        )

    def lathe(key, x, y, z, profile, n=32):
        verts = [
            (
                x + radius * math.cos(i * math.tau / n),
                y + radius * math.sin(i * math.tau / n),
                z + height,
            )
            for radius, height in profile
            for i in range(n)
        ]
        faces = [
            (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
            for j in range(len(profile) - 1)
            for i in range(n)
        ]
        mesh(key, verts, faces)

    def ellipsoid(key, p, scale):
        n, m = 14, 8
        xyz = [
            tuple(
                p[s] + scale[s] * u
                for s, u in enumerate(
                    (
                        math.sin(math.pi * j / m) * math.cos(i * math.tau / n),
                        math.sin(math.pi * j / m) * math.sin(i * math.tau / n),
                        -math.cos(math.pi * j / m),
                    )
                )
            )
            for j in range(m + 1)
            for i in range(n)
        ]
        mesh(
            key,
            xyz,
            [
                (
                    j * n + i,
                    j * n + (i + 1) % n,
                    (j + 1) * n + (i + 1) % n,
                    (j + 1) * n + i,
                )
                for j in range(m)
                for i in range(n)
            ],
        )

    def tube(key, points, r):
        pts = list(map(Vector, points))
        n = 8
        verts = []
        for j, p in enumerate(pts):
            tangent = (pts[min(j + 1, len(pts) - 1)] - pts[max(0, j - 1)]).normalized()
            side = tangent.cross(Vector((0, -1, 0)))
            if side.length < 0.02:
                side = tangent.cross(Vector((1, 0, 0)))
            side.normalize()
            up = tangent.cross(side).normalized()
            verts.extend(
                [
                    p
                    + r
                    * (
                        side * math.cos(i * math.tau / n)
                        + up * math.sin(i * math.tau / n)
                    )
                    for i in range(n)
                ]
            )
        mesh(
            key,
            verts,
            [
                (
                    j * n + i,
                    j * n + (i + 1) % n,
                    (j + 1) * n + (i + 1) % n,
                    (j + 1) * n + i,
                )
                for j in range(len(pts) - 1)
                for i in range(n)
            ],
        )

    # Wall with a real recess for the broad casement, rather than a glass shader.
    wy = 5.85
    left, right, bottom, top = -6.35, -1.4, 1.12, 5.45
    block(plaster, (-10, wy, 2.2), (7.30, 0.25, 10))
    block(plaster, (5.3, wy, 2.2), (13.4, 0.25, 10))
    block(plaster, ((left + right) / 2, wy, -1.44), (right - left, 0.25, 5.12))
    block(plaster, ((left + right) / 2, wy, 6.65), (right - left, 0.25, 2.40))
    block(sky, (-4, 7.75, 3.0), (9, 0.12, 8), 0)
    for i in range(37):
        x = rng.uniform(-7.4, -0.6)
        z = rng.uniform(-0.45, 1.35) + 0.16 * (x + 4) ** 2
        ellipsoid(
            rng.choice(garden),
            (x, rng.uniform(6.65, 7.35), z),
            (rng.uniform(0.3, 0.83), 0.24, rng.uniform(0.5, 0.95)),
        )
    for bx, bz in [(-6.0, 0.12), (-1.42, -0.22)]:
        sign = 1 if bx < -3 else -1
        # Narrow branch forks cross the muted masses outside.
        for j in range(3):
            zz = bz + 0.38 * j
            a = Vector((bx, 6.63, zz))
            b = a + Vector((sign * (0.31 + 0.11 * j), 0, 0.64))
            c = b + Vector((sign * 0.42, 0.035, 0.34))
            tube(bark, [a, b, c], 0.014 if j else 0.024)
            tube(bark, [b, b + Vector((-sign * 0.09, 0.05, 0.33))], 0.009)
            for k in range(5):
                leaf = c + Vector(
                    (
                        rng.uniform(-0.24, 0.24),
                        rng.uniform(-0.06, 0.08),
                        rng.uniform(-0.12, 0.14),
                    )
                )
                ellipsoid(
                    rng.choice(garden),
                    leaf,
                    (rng.uniform(0.06, 0.12), 0.035, rng.uniform(0.025, 0.06)),
                )
    for x in (left, right):
        block(shell, (x, 5.62, (top + bottom) / 2), (0.15, 0.32, top - bottom + 0.14))
    for z in (bottom, top):
        block(shell, ((left + right) / 2, 5.62, z), (right - left + 0.20, 0.31, 0.16))
    for x in (-4.66, -3.08):
        block(shell, (x, 5.73, (top + bottom) / 2), (0.063, 0.16, top - bottom))
    block(shell, ((left + right) / 2, 5.72, 3.33), (right - left, 0.15, 0.077))
    block(
        oak,
        ((left + right) / 2, 5.36, bottom - 0.05),
        (right - left + 0.40, 0.78, 0.16),
        0.04,
    )

    # The curtain is a gently scalloped woven panel gathered at the left jamb.
    verts = []
    nu, nv = 65, 10
    for j in range(nv):
        v = j / (nv - 1)
        for i in range(nu):
            u = i / (nu - 1)
            fold = math.cos(5 * math.tau * u)
            x = left - 0.2 + u * (0.84 + 0.28 * (1 - v)) - 0.08 * math.sin(math.pi * v)
            verts.append(
                (
                    x,
                    5.36 + (0.045 + 0.075 * (1 - v)) * fold,
                    2.27 + v * 3.27 + 0.051 * fold * (1 - v),
                )
            )
    mesh(
        linen,
        verts,
        [
            (j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i)
            for j in range(nv - 1)
            for i in range(nu - 1)
        ],
    )
    block(oak, (-3.85, 5.38, 5.57), (5.69, 0.085, 0.085), 0.035)

    block(sage, (-0.5, 4.75, -0.86), (24, 1.65, 2.17), 0.05)
    block(stone, (-0.5, 4.75, 0.24), (24, 1.90, 0.20), 0.055)
    for i in range(-7, 7):
        x = 1.56 * i
        block(sage, (x, 3.88, -0.85), (1.50, 0.09, 1.96), 0.027)
        block(inset, (x, 3.825, -0.86), (1.28, 0.034, 1.70), 0.025)
        block(sage, (x, 3.795, -0.86), (1.21, 0.037, 1.63), 0.026)
        ellipsoid(bronze, (x + 0.51, 3.735, -0.18), (0.048, 0.048, 0.048))
    block(grout, (1, 5.69, 0.76), (23, 0.06, 0.86), 0.008)
    for row in (0, 1):
        for i in range(-11, 13):
            x = i * 0.93 + row * 0.465
            block(tile, (x, 5.64, 0.529 + row * 0.425), (0.917, 0.086, 0.413), 0.018)

    # Round herb leaves on individually bent stems.
    px, py, pz = -4.87, 5.08, 1.17
    lathe(
        coral,
        px,
        py,
        pz,
        [
            (0.012, 0),
            (0.24, 0),
            (0.27, 0.04),
            (0.32, 0.45),
            (0.345, 0.47),
            (0.345, 0.53),
            (0.302, 0.53),
            (0.295, 0.46),
            (0.02, 0.46),
        ],
    )
    lathe(porcelain, px, py, pz, [(0.308, 0.346), (0.311, 0.372)])
    for i in range(17):
        a = rng.uniform(0, math.tau)
        radial = rng.uniform(0.11, 0.49)
        h = rng.uniform(0.28, 0.92)
        p = Vector((px, py, pz + 0.46))
        base = p + Vector(
            (0.77 * radial * math.cos(a), 0.77 * radial * math.sin(a), h * 0.87)
        )
        tip = base + Vector((0.21 * math.cos(a), 0.21 * math.sin(a), 0.19))
        mid = base.lerp(tip, 0.50) + Vector((0, 0, 0.035))
        sideways = Vector((-math.sin(a) * 0.106, math.cos(a) * 0.106, 0.023))
        tube(olive, [p, p.lerp(base, 0.47) + Vector((0, 0, 0.04)), base], 0.012)
        mesh(
            lightleaf if i % 3 == 0 else olive,
            [base, mid + sideways, tip, mid - sideways, mid + Vector((0, 0, 0.045))],
            [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)],
        )

    # Low contrast kitchenware brackets the action on the right.
    block(oak, (3.56, 5.34, 2.75), (4.35, 0.87, 0.15), 0.04)
    block(woodedge, (3.56, 4.91, 2.755), (4.31, 0.035, 0.104), 0.013)
    for x in (1.81, 5.25):
        block(bronze, (x, 5.65, 2.51), (0.07, 0.09, 0.40))
        tube(bronze, [(x, 5.67, 2.34), (x, 5.04, 2.68)], 0.028)
    z = 2.83
    for x, radius, h, mat in [(3.56, 0.29, 0.62, porcelain), (4.34, 0.32, 0.79, teal)]:
        lathe(
            mat,
            x,
            5.29,
            z,
            [
                (0.02, 0),
                (0.84 * radius, 0),
                (radius, 0.045),
                (radius, h - 0.07),
                (0.95 * radius, h - 0.027),
                (0.86 * radius, h),
                (0.01, h),
            ],
        )
        lathe(
            oak,
            x,
            5.29,
            z + h,
            [
                (0.01, 0),
                (0.88 * radius, 0),
                (0.98 * radius, 0.018),
                (0.98 * radius, 0.065),
                (0.88 * radius, 0.085),
                (0.015, 0.085),
            ],
        )
        ellipsoid(oak, (x, 5.29, z + h + 0.102), (0.062, 0.062, 0.048))
    for x, mugmat, sgn in [(1.98, teal, 1), (2.68, porcelain, 1)]:
        y = 5.32
        lathe(
            mugmat,
            x,
            y,
            z,
            [
                (0.015, 0),
                (0.135, 0),
                (0.158, 0.029),
                (0.175, 0.26),
                (0.174, 0.32),
                (0.157, 0.325),
                (0.148, 0.305),
                (0.13, 0.08),
                (0.01, 0.08),
            ],
        )
        pts = [
            (
                x + sgn * (0.152 + 0.139 * math.sin(j * math.pi / 16)),
                y,
                z + 0.183 + 0.095 * math.cos(j * math.pi / 16),
            )
            for j in range(17)
        ]
        tube(mugmat, pts, 0.032)

    # A stack of saucers rests low on the far right.
    for k in range(4):
        lathe(
            shell,
            3.19,
            4.69,
            0.342 + 0.047 * k,
            [
                (0.01, 0.009),
                (0.25, 0.010),
                (0.37, 0.033),
                (0.50, 0.085),
                (0.52, 0.093),
                (0.53, 0.077),
                (0.51, 0.056),
                (0.30, 0.008),
                (0.21, -0.005),
                (0.01, -0.005),
            ],
        )
    # The lower edge of the towel hangs over the countertop with two woven stripes.
    tx, ty = 1.35, 3.805
    v, trows = [], []
    profile = [
        (-0.15, 0.025),
        (-0.14, 0.12),
        (-0.10, 0.235),
        (-0.073, 0.302),
        (-0.04, 0.34),
        (0.05, 0.353),
        (0.3, 0.355),
        (0.52, 0.359),
        (0.62, 0.36),
    ]
    for j, (dy, zz) in enumerate(profile):
        row = []
        for i in range(21):
            x = (i / 20 - 0.5) * 0.94
            fold = 0.014 * math.cos(i / 20 * math.pi * 6 + 0.33 * j)
            row.append(len(v))
            v.append((tx + x, ty + dy + 0.3 * fold, zz + fold))
        trows.append(row)
    for i in range(20):
        for j in range(len(profile) - 1):
            pids = (trows[j][i], trows[j][i + 1], trows[j + 1][i + 1], trows[j + 1][i])
            mesh(
                thread if i in (3, 16) else fabric, [v[k] for k in pids], [(0, 1, 2, 3)]
            )

    # Three clothbound cookbooks with gently offset page blocks and projecting covers.
    def book_part(key, x, y, z, width, depth, height, base_x, base_z, angle):
        corners = []
        co, si = math.cos(angle), math.sin(angle)
        for k in (-1, 1):
            for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
                px = x + i * width / 2
                pz = z + k * height / 2
                corners.append(
                    (
                        base_x + px * co + pz * si,
                        y + j * depth / 2,
                        base_z - px * si + pz * co,
                    )
                )
        mesh(
            key,
            corners,
            [
                (3, 2, 1, 0),
                (4, 5, 6, 7),
                (0, 1, 5, 4),
                (1, 2, 6, 5),
                (2, 3, 7, 6),
                (3, 0, 4, 7),
            ],
            0.006,
            False,
        )

    for i, (x, angle, h) in enumerate(
        [(4.92, -0.13, 0.68), (5.11, -0.085, 0.74), (5.31, 0.12, 0.61)]
    ):
        thick = 0.129 + 0.014 * i
        args = (x, 2.837, angle)
        book_part(paper, 0, 5.27, h / 2, thick, 0.31, h - 0.025, *args)
        for side in (-1, 1):
            book_part(
                bookcloth[i], side * thick * 0.5, 5.272, h / 2, 0.017, 0.34, h, *args
            )
        book_part(bookcloth[i], 0, 5.106, h / 2, thick + 0.015, 0.018, h, *args)
    collection = bpy.data.collections.new("Daylit home kitchen")
    bpy.context.scene.collection.children.link(collection)
    for (key, bevel, smooth), (verts, faces) in batches.items():
        data = bpy.data.meshes.new("Kitchen " + key)
        data.from_pydata(verts, [], faces)
        data.materials.append(materials[key])
        if smooth:
            for poly in data.polygons:
                poly.use_smooth = True
        data.update()
        ob = bpy.data.objects.new("Kitchen · " + key, data)
        collection.objects.link(ob)
        if bevel:
            mod = ob.modifiers.new("Soft edges", "BEVEL")
            mod.width = bevel
            mod.segments = 3
            mod.harden_normals = True
            mod = ob.modifiers.new("Face normals", "WEIGHTED_NORMAL")
            mod.keep_sharp = True
    return collection
