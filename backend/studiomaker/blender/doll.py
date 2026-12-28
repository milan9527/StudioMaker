# The house style of 3D characters: figures in the manner of collectible anime figurines. The head and face are always built here, so that every character is
# appealing: a smooth rounded head on which eyes, brows and mouth lie like fine prints, without modelled lips, nostrils or glass eyes. The artists' scripts add
# hair, clothes and props with the helpers at the end. Sent in front of the scripts together with puppet.py; the same sandbox rules apply.

def shade(name, color, roughness=0.55, glow=0.0, soft=0.0, sheen=0.0, gradient=False, metallic=0.0, coat=0.0):
    """A material. gradient: takes its colour (and transparency) from the vertices of a print."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    rgb = (*color[:3], 1)
    b.inputs["Base Color"].default_value = rgb
    b.inputs["Roughness"].default_value = roughness
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Specular IOR Level"].default_value = 0.0 if gradient else 0.35
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.15
    b.inputs["Sheen Weight"].default_value = sheen
    b.inputs["Subsurface Weight"].default_value = soft
    b.inputs["Subsurface Radius"].default_value = (0.05, 0.02, 0.012)
    b.inputs["Emission Color"].default_value = rgb
    b.inputs["Emission Strength"].default_value = glow
    if gradient:
        ink = nodes.new("ShaderNodeVertexColor")
        ink.layer_name = "ink"
        links.new(ink.outputs["Color"], b.inputs["Base Color"])
        links.new(ink.outputs["Color"], b.inputs["Emission Color"])
        links.new(ink.outputs["Alpha"], b.inputs["Alpha"])
    return m


def srgb(code):
    """A colour from "#rrggbb"."""
    value = [int(code[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in value)


def tone_up(c):
    """Skin a little warmer and richer than its nominal colour, as the film response washes it out."""
    k = clamp((0.3 * c[0] + 0.6 * c[1] + 0.1 * c[2] - 0.25) / 0.4)          # tanned and dark skin is rich enough by itself
    return (min(1.0, c[0] * (1 + 0.04 * k)), c[1] * (1 - 0.07 * k), c[2] * (1 - 0.16 * k))


def solid(name, verts, faces, material, parent=None, smooth=True, levels=0):
    """An object from vertices and faces; levels: subdivision."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    mesh.materials.append(material)
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    if levels:
        s = o.modifiers.new("Smooth", "SUBSURF")
        s.levels = s.render_levels = levels
    if parent:
        o.parent = parent
    return o


def joint(name, location, parent=None):
    """An Empty to which moving parts are parented; location in the coordinates of its parent."""
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.location = location
    o.empty_display_size = 0.02
    if parent:
        o.parent = parent
    return o


def head_radius(d, size, chin=0.5):
    """Distance from the middle of the head to its surface in the unit direction d. size: height of the bare head."""
    x, y, z = d.x, d.y, d.z
    w, front, back, top, low = 0.478, 0.445, 0.50, 0.545, 0.50
    depth = front if y < 0 else back
    p = 2.2
    base = (abs(x / w) ** p + abs(y / depth) ** p + abs(z / (top if z > 0 else low)) ** p) ** (-1 / p)
    # Cheeks full and low, then a small soft chin
    lower = clamp(-z * 1.25)
    base *= 1 - (0.01 + 0.075 * chin) * smoothstep((lower - 0.25) / 0.7) * smoothstep((abs(x) - 0.05) * 1.4)
    base *= 1 + 0.030 * math.exp(-((abs(x) - 0.60) ** 2 + (z + 0.45) ** 2) / 0.06) * (1 if y < 0.1 else 0)
    base *= 1 - 0.028 * math.exp(-((z - 0.02) ** 2) / 0.02) * (1 if y < 0 else 0) * math.exp(-(x ** 2) / 0.5)       # shallow hollow at eye level
    base *= 1 - FACE["slim"] * smoothstep((0.35 - z) / 0.5) * smoothstep(abs(x) * 1.6)
    if FACE["nose"] and y < 0:
        base += FACE["nose"] * math.exp(-(x / 0.105) ** 2 - ((z + 0.36) / (0.075 if z < -0.36 else 0.17)) ** 2)
    return base * size


def make_doll(name, height=1.40, head=0.52, skin="#FFD9C2", eye="#8A4B2A", eye_shape="round", hair="#241B1E", brow="", chin=0.5, age="young", blush=0.55, lash="#2A1D22", body_width=1.0):
    """Joints, head and face of a figure; returns the dict that the engine needs plus "face_point" and "skin" for the artist.

    height: with the bare head, in metres; head: height of the bare head (0.50 for the usual 2.8 heads; about height / 4 for slender figures of an animated feature film). eye_shape: "round" (sweet, lively), "sharp" (cool, proud),
    "gentle" (kind, sleepy), "fox" (sly). age: "child", "young", "adult", "old".
    """
    size = head
    neck_z = height - size * 0.93
    root = joint(name + " root", (0, 0, 0))
    slender = clamp((height / head - 2.95) / 1.5)          # 0 for a figurine of 2.8 heads, 1 for a grown-up of 4.5: longer legs, broader shoulders, a waist
    hip_z = neck_z * (0.44 + 0.085 * slender)
    torso = joint(name + " torso", (0, 0, hip_z), root)
    neck = joint(name + " head", (0, 0.005, neck_z - hip_z), torso)
    middle = Vector((0, 0, size * 0.47))              # of the head, seen from the neck joint
    wide = 0.084 * body_width * height / 1.4 * (1 + 0.16 * slender)
    shoulder = neck_z - 0.062
    parts = {"root": root, "torso": torso, "head": neck, "height": height, "head_size": size * 1.05, "head_center": (0, -0.3 * size, neck_z + size * 0.42)}
    arm, leg = (shoulder - hip_z * 0.80) * 0.5, hip_z
    for side, sign in (("l", 1), ("r", -1)):
        upper = joint(f"{name} arm {side}", (sign * wide, 0, shoulder - hip_z), torso)
        fore = joint(f"{name} fore {side}", (0, 0, -arm), upper)
        hand = joint(f"{name} hand {side}", (0, 0, -arm * 0.86), fore)
        thigh = joint(f"{name} leg {side}", (sign * wide * 0.56, 0, hip_z), root)
        shin = joint(f"{name} shin {side}", (0, 0, -leg * 0.47), thigh)
        foot = joint(f"{name} foot {side}", (0, 0, -leg * 0.40), shin)
        parts |= {"arm_" + side: upper, "fore_" + side: fore, "hand_" + side: hand, "leg_" + side: thigh, "shin_" + side: shin, "foot_" + side: foot}
    parts |= {"arm_length": arm, "fore_length": arm * 0.86, "thigh_length": leg * 0.47, "shin_length": leg * 0.40, "ankle": leg * 0.13, "shoulder_width": wide, "hip_z": hip_z,
              "shoulder_z": shoulder - hip_z, "neck_z": neck_z - hip_z, "middle": middle, "size": size, "slender": slender}

    tone = srgb(skin)
    flesh = shade(name + " skin", tone_up(tone), 0.6, 0.16, 0.10)
    parts["skin"], parts["skin_color"] = flesh, tone

    def surface(d):
        d = d.normalized()
        return middle + d * head_radius(d, size, chin)

    def face_point(x, z, lift=0.0):
        """The point on the front of the head at x (to the figure's left) and z (up) from the middle of the head, in head heights; lift: metres above the skin."""
        x, z = x * size, z * size
        y = -0.4 * size
        for i in range(12):                 # walk along the depth until the point lies on the surface
            d = Vector((x, y, z))
            y *= head_radius(d.normalized(), size, chin) / d.length if abs(y) > 1e-5 else 1
        at = Vector((x, y, z))
        n = at.normalized().lerp(Vector((0, -1, 0)), 0.35).normalized()
        return middle + at + n * lift

    parts["face_point"], parts["surface"] = face_point, surface

    # Head
    rows, cols, verts, faces = 80, 128, [], []
    for i in range(rows + 1):
        v = math.pi * i / rows
        for j in range(cols):
            u = math.tau * j / cols
            verts.append(surface(Vector((math.sin(v) * math.cos(u), math.sin(v) * math.sin(u), math.cos(v) + 1e-6))))
    for i in range(rows):
        for j in range(cols):
            a, b = i * cols + j, i * cols + (j + 1) % cols
            faces.append((a, a + cols, b + cols, b))
    parts["skull"] = solid(name + " skull", verts, faces, flesh, neck, levels=1)
    loft(name + " neck", [((0, 0.012, -0.05), 0.036 * height, 0.034 * height), ((0, 0.008, size * 0.12), 0.030 * height, 0.030 * height)], flesh, neck)
    for sign in (1, -1):                     # ears: small and simple
        ear = [((sign * size * 0.505, 0.045 * size, size * 0.40), size * 0.02, size * 0.05), ((sign * size * 0.535, 0.055 * size, size * 0.40), size * 0.045, size * 0.085),
               ((sign * size * 0.56, 0.075 * size, size * 0.41), size * 0.035, size * 0.07), ((sign * size * 0.567, 0.085 * size, size * 0.41), size * 0.004, size * 0.01)]
        loft(name + " ear", ear, flesh, neck, axis="x")

    # ---- prints on the face
    ink = shade(name + " print", (1, 1, 1), 0.9, 0.16, gradient=True)

    def print_mesh(label, grid, colors, parent=neck):
        """grid: rows of (x, z, lift) in head heights; colors: the same rows of (r, g, b, a)."""
        n = len(grid[0])
        verts = [face_point(*p) for row in grid for p in row]
        faces = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(len(grid) - 1) for j in range(n - 1)]
        o = solid(name + " " + label, verts, faces, ink, parent)
        layer = o.data.color_attributes.new("ink", "FLOAT_COLOR", "POINT")
        layer.data.foreach_set("color", [c for row in colors for color in row for c in (color if len(color) == 4 else (*color, 1.0))])
        o.visible_shadow = False
        return o

    def disc(label, cx, cz, outline, lift, color, rings=7, around=48):
        """A filled star-shaped print. outline(angle) -> radius (x, z); color(r, angle) with r from 0 in the middle to 1 at the edge."""
        grid, colors = [], []
        for i in range(rings + 1):
            r = i / rings
            row, tint = [], []
            for j in range(around + 1):
                a = math.tau * j / around
                rx, rz = outline(a)
                row.append((cx + rx * r, cz + rz * r, lift))
                tint.append(color(r, a))
            grid.append(row)
            colors.append(tint)
        return print_mesh(label, grid, colors)

    def band(label, upper, lower, lift, color, steps=28, across=3):
        """A print between two curves; each takes 0..1 and returns (x, z)."""
        grid, colors = [], []
        for i in range(across + 1):
            k = i / across
            row, tint = [], []
            for j in range(steps + 1):
                s = j / steps
                a, b = upper(s), lower(s)
                row.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, lift))
                tint.append(color(k, s) if callable(color) else color)
            grid.append(row)
            colors.append(tint)
        return print_mesh(label, grid, colors)

    # Eye shapes: half width, height above and below the middle, tilt of the outer corner, lid droop
    shapes = {"round": (0.098, 0.122, 0.092, 0.022, 0.00), "sharp": (0.106, 0.092, 0.078, 0.046, 0.05), "gentle": (0.102, 0.096, 0.080, 0.006, 0.08), "fox": (0.108, 0.080, 0.068, 0.056, 0.10)}
    ew, eu, ed, tilt, droop = shapes[eye_shape]
    if age == "child":
        ew, eu, ed = ew * 1.06, eu * 1.12, ed * 1.1
    if age == "old":
        ew, eu, ed = ew * 0.72, eu * 0.52, ed * 0.5
    ew, eu, ed = ew * FACE["eye"], eu * FACE["eye"], ed * FACE["eye"]
    ex, ez = 0.200, -0.085
    iris, dark = srgb(eye), srgb(lash)
    tone_of = lambda c, k: tuple(clamp(v * k) for v in c)
    blend = lambda a, b, k: tuple(p + (q - p) * k for p, q in zip(a, b))

    def rim(sign, s, upper):
        """The edge of an eye from the inner (s = 0) to the outer corner (s = 1)."""
        x = -ew + 2 * ew * s
        bow = math.sin(math.pi * s) ** (0.62 if upper else 0.8)
        lean = tilt * (s - 0.35)
        z = (eu * bow * (1 - 0.10 * math.cos(math.pi * s)) if upper else -ed * bow * (1 - 0.10 * math.cos(math.pi * s))) + lean
        return (sign * (ex + x), ez + z)

    def inside(sign, cx, cz, dx, dz):
        """How far one can go from a point in a direction before leaving the eye."""
        k = 0.0
        while k < 1.0:
            x, z = cx + dx * (k + 0.04), cz + dz * (k + 0.04)
            s = (sign * x - ex + ew) / (2 * ew)
            if not 0 <= s <= 1 or not rim(sign, s, False)[1] + 0.002 <= z <= rim(sign, s, True)[1] - 0.004:
                return k
            k += 0.04
        return 1.0

    pupils, eyes, beads = [], [], FACE["face"] == "bead"
    glass, light = shade(name + " bead", tuple(v * 0.16 + 0.004 for v in iris), 0.12, coat=1.0), shade(name + " bead light", (1, 1, 1), 0.5, glow=1.6)

    def ball(label, at, rx, ry, rz, material):
        rings = [((at.x, at.y, at.z + rz * math.sin(b)), rx * math.cos(b), ry * math.cos(b)) for b in (math.pi * (i / 12 - 0.5) * 0.998 for i in range(13))]
        return loft(label, rings, material, neck, around=24, levels=1)

    for sign in (1, -1):
        side = "L" if sign > 0 else "R"
        if beads:
            pupils.append(joint(f"{name} pupil {side}", (0, 0, 0), neck))
            continue
        white = lambda k, s: (*blend((0.62, 0.64, 0.74), (0.97, 0.97, 1.0), clamp(k * 3.2)), 1.0)
        band(f"white {side}", lambda s: rim(sign, s, True), lambda s: rim(sign, s, False), 0.0012, white, across=8)
        pupils.append(joint(f"{name} pupil {side}", (0, 0, 0), neck))
        thick = {"young": 0.026, "child": 0.026, "adult": 0.022, "old": 0.012}[age]

        def top(s):                                                 # the upper lash: a tapered stroke with a flick at the outer corner
            x, z = rim(sign, s, True)
            flick = smoothstep((s - 0.80) / 0.2)
            return (x + sign * 0.020 * flick, z + thick * (0.35 + 0.65 * math.sin(math.pi * min(1.0, s * 0.62 + 0.18))) + 0.012 * flick * (1 if tilt >= 0 else -0.6))

        def under(s):
            x, z = rim(sign, s, True)
            return (x + sign * 0.020 * smoothstep((s - 0.80) / 0.2), z - 0.004 - 0.16 * droop * math.sin(math.pi * s) + 0.010 * smoothstep((s - 0.86) / 0.14) * (1 if tilt >= 0 else -0.6))

        eyes.append(band(f"lash {side}", top, under, 0.0044, (*dark, 1.0), 36))
        low = lambda s: rim(sign, 0.30 + 0.64 * s, False)
        eyes.append(band(f"lower {side}", low, lambda s: (low(s)[0], low(s)[1] - 0.0065 * math.sin(math.pi * s)), 0.0040, (*blend(dark, tone, 0.35), 1.0), 20, 1))
        if age != "old":
            crease = lambda s: (rim(sign, 0.12 + 0.76 * s, True)[0], rim(sign, 0.12 + 0.76 * s, True)[1] + thick + 0.018)
            eyes.append(band(f"crease {side}", crease, lambda s: (crease(s)[0], crease(s)[1] - 0.0055 * math.sin(math.pi * s)), 0.0016, (*blend(tone, dark, 0.42), 1.0), 20, 1))
    parts["pupils"], parts["eyes"] = pupils, eyes

    def look(gx, gz):
        """Irises for one direction of the gaze, cut to the opening of the eye. Eyes jump from place to place, so there is one set for each direction, like the mouths."""
        made = []
        for sign in (1, -1):
            if beads:                       # glossy beads pressed into the face
                r = {"round": 0.052, "sharp": 0.046, "gentle": 0.046, "fox": 0.043}[eye_shape] * (0.8 if age == "old" else 1.12 if age == "child" else 1.0) * size
                at = face_point(sign * 0.178 + gx * 0.020, ez + gz * 0.018, 0.0)
                made.append(ball("bead", at, r, r * 0.62, r * 1.22, glass))
                made.append(ball("bead light", at + Vector((-r * 0.30, -r * 0.56, r * 0.46)), r * 0.24, r * 0.12, r * 0.26, light))
                continue
            rx = (0.080 if age != "old" else 0.042) * FACE["eye"]
            rz = max((eu + ed) * 0.60, rx * 1.05)
            cx, cz = sign * (ex - 0.006) + gx * (0.034 if age != "old" else 0.026), ez + 0.012 + gz * (0.014 if gz > 0 else 0.036)

            def edge(a, sign=sign, cx=cx, cz=cz):
                dx, dz = rx * math.cos(a), rz * math.sin(a)
                k = inside(sign, cx, cz, dx, dz)
                return dx * k, dz * k

            def colour(r, a):
                up = math.sin(a) * r                                     # darker under the lid, glowing at the bottom
                c = blend(tone_of(iris, 1.55), tone_of(iris, 0.42), clamp(0.5 + 0.62 * up))
                c = blend(c, tone_of(iris, 0.22), smoothstep((r - 0.80) / 0.14))
                c = blend(tone_of(iris, 0.10), c, smoothstep((r - 0.36) / 0.10))
                return (*c, 1.0)

            made.append(disc("iris", cx, cz, edge, 0.0024, colour, 14))
            shine = (0.026, 0.030) if age != "old" else (0.014, 0.014)
            made.append(disc("shine", cx - 0.020, cz + rz * 0.42 - max(0.0, gz) * 0.02, lambda a: (shine[0] * math.cos(a), shine[1] * math.sin(a)), 0.0036, lambda r, a: (1.6, 1.6, 1.6, 1.0), 3, 24))
            if gz > -0.7:
                made.append(disc("spark", cx + 0.024, cz - rz * 0.48, lambda a: (shine[0] * 0.45 * math.cos(a), shine[1] * 0.42 * math.sin(a)), 0.0036, lambda r, a: (1.4, 1.4, 1.5, 0.95), 3, 20))
        return made

    parts["look"], parts["beads"] = look, beads
    if beads:
        eyes.append(joint(name + " open", (0, 0, 0), neck))

    # Nose: a soft touch of shadow. Cheeks: a breath of colour that fades out
    disc("nose", 0.004, -0.185, lambda a: (0.013 * math.cos(a), 0.0085 * math.sin(a)), 0.0012, lambda r, a: (*blend(tone, srgb("#C4705C"), 0.55), 0.75 * (1 - r ** 2)), 5, 24)
    if blush:
        for sign in (1, -1):
            disc("cheek", sign * 0.305, -0.240, lambda a: (0.085 * math.cos(a), 0.050 * math.sin(a)), 0.0010, lambda r, a: (*srgb("#FF8E86"), blush * (1 - smoothstep(r)) * 0.8), 9, 36)
    if age in ("old", "adult"):
        for sign in (1, -1):
            for i in range(2 if age == "old" else 0):                    # laugh lines at the corners of the eyes
                a = lambda s, i=i: (sign * (ex + ew * 1.25 + 0.045 * s), ez + 0.012 - 0.030 * i + (0.018 - 0.026 * i) * s)
                band("line", a, lambda s, a=a: (a(s)[0], a(s)[1] - 0.006 * math.sin(math.pi * s)), 0.0016, (*blend(tone, srgb("#8A4B3A"), 0.5), 0.9), 10, 1)

    hair_tone = srgb(brow) if brow else blend(srgb(hair), srgb("#5A4038"), 0.25)

    def brows(emotion):
        """(raise, inner end up, arch) of the brows in every mood."""
        raised, inner, arch = {"calm": (0, 0, 0.018), "happy": (0.020, 0.004, 0.030), "angry": (-0.020, -0.052, 0.004), "sad": (0.004, 0.048, 0.006), "scared": (0.024, 0.044, 0.012),
                               "surprised": (0.046, 0.006, 0.034), "tender": (0.010, 0.018, 0.022)}[emotion]
        thick = {"old": 0.034, "adult": 0.021}.get(age, 0.0165)
        base = ez + eu + (0.070 if age != "old" else 0.085)
        made = []
        for sign in (1, -1):
            line = lambda s: (sign * (ex - ew * 0.92 + ew * 1.95 * s), base + raised + inner * (1 - s) ** 1.4 + arch * math.sin(math.pi * (0.15 + 0.75 * s)) + tilt * 0.6 * (s - 0.4))
            half = lambda s: thick * 0.5 * (0.35 + 0.65 * math.sin(math.pi * min(1.0, 0.30 + 0.70 * (1 - s))))
            made.append(band("brow", lambda s: (line(s)[0], line(s)[1] + half(s)), lambda s: (line(s)[0], line(s)[1] - half(s)), 0.0050, (*hair_tone, 1.0), 24, 2))
        if emotion == "sad":
            made.append(disc("tear", ex + 0.035, ez - ed - 0.045, lambda a: (0.016 * math.cos(a) * (1 - 0.45 * max(0, math.sin(a))), 0.026 * math.sin(a)), 0.0056,
                             lambda r, a: (*blend((0.75, 0.92, 1.0), (0.30, 0.62, 0.95), r ** 2), 0.92), 6, 28))
        if emotion == "scared":
            made.append(disc("sweat", 0.345, 0.12, lambda a: (0.017 * math.cos(a) * (1 - 0.6 * max(0, math.sin(a))), 0.030 * math.sin(a)), 0.0050, lambda r, a: (*blend((0.80, 0.94, 1.0), (0.35, 0.66, 0.95), r ** 2), 0.9), 6, 28))
        if emotion in ("happy", "tender"):
            for sign in (1, -1):
                made.append(disc("glow", sign * 0.300, -0.220, lambda a: (0.095 * math.cos(a), 0.056 * math.sin(a)), 0.0018, lambda r, a: (*srgb("#FF7F7C"), 0.62 * (1 - smoothstep(r))), 9, 36))
        return made

    def lids():
        made = []
        for sign in (1, -1):
            if beads:
                bow = lambda s: (sign * 0.178 + (s - 0.5) * 0.15, ez - 0.010 - 0.030 * math.sin(math.pi * s))
                made.append(band("closed", bow, lambda s: (bow(s)[0], bow(s)[1] - 0.020 * math.sin(math.pi * (0.10 + 0.80 * s))), 0.0050, (*dark, 1.0), 28, 2))
                continue
            cover = lambda a: (ew * 1.10 * math.cos(a), (eu * 1.16 if math.sin(a) > 0 else ed * 1.10) * math.sin(a) + tilt * 0.5 * math.cos(a) * sign * 0)
            made.append(disc("lid", sign * ex, ez, cover, 0.0062, lambda r, a: (*tone, 1.0), 5, 40))
            made[-1].data.materials[0] = flesh
            arc = lambda s: (sign * (ex - ew + 2 * ew * s), ez - ed * 0.30 - 0.030 * math.sin(math.pi * s) + tilt * 0.6 * (s - 0.3))
            made.append(band("closed", arc, lambda s: (arc(s)[0], arc(s)[1] - 0.017 * math.sin(math.pi * (0.12 + 0.80 * s))), 0.0074, (*dark, 1.0), 28, 2))
        return made

    mz = -0.300
    red, deep, lip = srgb("#C9434A"), srgb("#5E1B22"), srgb("#B4584F")

    def mouth(opening, width, smile):
        half = (0.036 + 0.040 * width) * (1 + 0.18 * max(0.0, smile)) * (0.8 if age == "child" else 1.0)
        corner = 0.020 * smile
        if opening < 0.09:
            half *= 0.92
            line = lambda s: ((-1 + 2 * s) * half, mz + corner * ((2 * s - 1) ** 2) - corner * 0.35)
            return [band("lips", line, lambda s: (line(s)[0], line(s)[1] - 0.0095 * math.sin(math.pi * (0.10 + 0.80 * s))), 0.0044, (*blend(lip, deep, 0.45), 1.0), 24, 2)]
        up, down = 0.010 + 0.014 * opening, 0.020 + 0.092 * opening
        top = lambda s: ((-1 + 2 * s) * half, mz + corner * (2 * s - 1) ** 2 + up * math.sin(math.pi * s) ** 0.8 * (0.4 if smile > 0.3 else 1.0))
        base = lambda s: ((-1 + 2 * s) * half * (1 - 0.10 * math.sin(math.pi * s)), mz + corner * (2 * s - 1) ** 2 - down * math.sin(math.pi * s) ** 0.62)
        between = lambda s, k: (top(s)[0] + (base(s)[0] - top(s)[0]) * k, top(s)[1] + (base(s)[1] - top(s)[1]) * k)
        made = [band("inside", top, base, 0.0042, lambda k, s: (*blend(deep, tone_of(deep, 1.5), k), 1.0), 28, 6)]
        if opening > 0.25:                                           # tongue as a rounded hill at the bottom
            made.append(band("tongue", lambda s: between(0.22 + 0.56 * s, 1 - 0.44 * math.sin(math.pi * s) ** 0.7), lambda s: between(0.22 + 0.56 * s, 0.985), 0.0050, (*blend(red, (1, 0.55, 0.52), 0.45), 1.0), 20, 3))
        if width > 0.35 and opening > 0.14:                           # one clean row of upper teeth
            made.append(band("teeth", lambda s: between(0.12 + 0.76 * s, 0.03), lambda s: between(0.12 + 0.76 * s, 0.03 + 0.22 * math.sin(math.pi * s) ** 0.5), 0.0050, (0.96, 0.95, 0.95, 1.0), 20, 2))
        rimline = lambda s: (between(s, 0)[0], between(s, 0)[1] + 0.0050)
        made.append(band("edge", rimline, lambda s: (rimline(s)[0], rimline(s)[1] - 0.0075), 0.0054, (*blend(lip, deep, 0.55), 1.0), 24, 1))
        return made

    parts["brows"], parts["lids"], parts["mouth"] = brows, lids, mouth
    return parts


# ---------------------------------------------------------------- helpers for hair, clothes and props
def loft(name, rings, material, parent=None, axis="z", around=28, levels=1, wave=None, close=True, square=2.0):
    """A smooth body through rings: [((x, y, z), radius_x, radius_y), ...]. axis "z": rings lie flat; "x": upright, facing sideways. wave(ring_index, angle) -> factor for folds.
    square > 2 makes the section boxier."""
    verts, faces = [], []
    for i, (c, rx, ry) in enumerate(rings):
        for j in range(around):
            a = math.tau * j / around
            k = wave(i, a) if wave else 1.0
            ca, sa = math.cos(a), math.sin(a)
            u, v = rx * k * math.copysign(abs(ca) ** (2 / square), ca), ry * k * math.copysign(abs(sa) ** (2 / square), sa)
            verts.append((c[0] + u, c[1] + v, c[2]) if axis == "z" else (c[0], c[1] + u, c[2] + v))
    n = len(rings)
    for i in range(n - 1):
        for j in range(around):
            a, b = i * around + j, i * around + (j + 1) % around
            faces.append((a, b, b + around, a + around))
    if close:
        faces += [tuple(range(around))[::-1], tuple((n - 1) * around + j for j in range(around))]
    return solid(name, verts, faces, material, parent, levels=levels)


def combed(o, across):
    """Remember for every vertex where it lies across the strand, for looks that draw single hairs."""
    o.data.attributes.new("strand", "FLOAT", "POINT").data.foreach_set("value", across)


def lock(name, points, width, material, parent=None, thick=0.45, tip=0.06, root=0.55, flat=None, across=10, steps=20):
    """A sculpted lock of hair, ribbon or leaf: a full, tapered form along a smooth curve through points [(x, y, z), ...]. width: its greatest width in metres; thick: thickness in relation
    to the width; root and tip: how wide it begins and ends; flat: the point the broad side faces away from; for hair always d["middle"]. Closed loops such as a ring or bow end where they begin."""
    pts = [Vector(p) for p in points]
    pts = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]

    def at(s):
        s = clamp(s, 0, 0.99999) * (len(pts) - 3)
        i, k = int(s), s - int(s)
        a, b, c, d = pts[i:i + 4]
        return 0.5 * (2 * b + (c - a) * k + (2 * a - 5 * b + 4 * c - d) * k * k + (3 * b - a - 3 * c + d) * k ** 3)

    verts, faces, center = [], [], Vector(flat) if flat else None
    for i in range(steps + 1):
        s = i / steps
        p, ahead = at(s), (at(s + 0.01) - at(s - 0.01)).normalized()
        away = (p - center) if center else Vector((0, -1, 0.2))
        side = ahead.cross(away)
        side = side.normalized() if side.length > 1e-5 else Vector((1, 0, 0))
        out = side.cross(ahead).normalized()
        w = width * 0.5 * (root + (1 - root) * smoothstep(s / 0.35)) * (1 - (1 - tip) * smoothstep((s - 0.38) / 0.62) ** 1.15)
        for j in range(across):
            a = math.tau * j / across
            verts.append(p + side * math.cos(a) * w + out * math.sin(a) * w * thick * (1.0 if math.sin(a) > 0 else 0.55))
    for i in range(steps):
        for j in range(across):
            a, b = i * across + j, i * across + (j + 1) % across
            faces.append((a, b, b + across, a + across))
    faces += [tuple(range(across))[::-1], tuple(steps * across + j for j in range(across))]
    made = solid(name, verts, faces, material, parent, levels=1)
    combed(made, [0.5 + 0.5 * math.cos(math.tau * (n % across) / across) + 3.1 * (len(points) + points[0][0] * 9) for n in range(len(verts))])
    return made


def hair_cap(name, doll, material, line=0.20, side=-0.02, back=-0.42, thick=0.030):
    """The hair close to the skull. line: height of the hairline above the forehead's middle, side: its height at the temples, back: at the nape, all in head heights from the middle of the head."""
    rows, cols, verts, faces = 26, 144, [], []
    size, middle = doll["size"], doll["middle"]
    for j in range(cols):
        u = math.tau * j / cols
        front = max(0.0, -math.sin(u))
        edge = back + (side - back) * smoothstep((0.35 - math.sin(u)) / 0.55) if math.sin(u) > -0.2 else side + (line - side) * smoothstep((front - 0.2) / 0.6)
        for i in range(rows + 1):
            stop = math.acos(clamp(edge / 0.52, -0.98, 0.98))
            v = stop * (i / rows) ** 0.92
            d = Vector((math.sin(v) * math.cos(u), math.sin(v) * math.sin(u), math.cos(v) + 1e-6))
            comb = 0.30 * abs(math.sin(u * 9 + 0.6 * math.sin(3 * u))) * smoothstep(i / rows * 3)        # strands combed from the crown
            lift = thick * (0.85 + comb) * (1 - 0.75 * smoothstep((i / rows - 0.86) / 0.14))
            verts.append(doll["surface"](d) + d.normalized() * size * lift)
    for j in range(cols):
        for i in range(rows):
            a, b = j * (rows + 1) + i, (j + 1) % cols * (rows + 1) + i
            faces.append((a, a + 1, b + 1, b))
    material["hair"] = 1                  # so that a look can treat it as hair
    made = solid(name, verts, faces, material, doll["head"], levels=1)
    combed(made, [(n // (rows + 1)) / cols * 14 for n in range(len(verts))])
    return made


def on_head(doll, x, y, z, lift=0.03):
    """A point just above the skull in the direction (x to the left, y to the back, z up), for the roots of locks."""
    d = Vector((x, y, z)).normalized()
    return doll["surface"](d) + d * doll["size"] * lift


def limb_tube(name, doll, joint_name, length, r0, r1, material, bulge=0.0, start=0.0):
    """A round-ended sleeve or trouser leg that hangs from a joint."""
    n = 9
    rings = [((0, 0, start + r0 * 0.75), r0 * 0.25, r0 * 0.25), ((0, 0, start + r0 * 0.5), r0 * 0.8, r0 * 0.8)]
    rings += [((0, 0, start - length * i / n), r0 + (r1 - r0) * i / n + bulge * math.sin(math.pi * i / n), r0 + (r1 - r0) * i / n + bulge * math.sin(math.pi * i / n)) for i in range(n + 1)]
    rings += [((0, 0, start - length - r1 * 0.5), r1 * 0.8, r1 * 0.8), ((0, 0, start - length - r1 * 0.75), r1 * 0.25, r1 * 0.25)]
    return loft(name, rings, material, doll[joint_name])


def hands(doll, material=None, size=0.036):
    """Small soft hands with a thumb and four short fingers, slightly curled."""
    for side, sign in (("l", 1), ("r", -1)):
        parent, m = doll["hand_" + side], material or doll["skin"]
        loft("palm", [((0, 0, 0.012), size * 0.42, size * 0.50), ((0, 0, -size * 0.3), size * 0.50, size * 0.80), ((0, 0, -size * 0.95), size * 0.46, size * 0.86), ((0, 0, -size * 1.25), size * 0.30, size * 0.60)], m, parent)
        for i in range(4):
            y = (-0.60 + 0.40 * i) * size
            curl = 0.30 + 0.06 * i
            lock("finger", [(0, y, -size * 0.9), (-sign * size * 0.06, y * 1.04, -size * 1.5), (-sign * size * curl, y * 1.02, -size * (2.0 - 0.10 * abs(i - 1.2)))], size * 0.40, m, parent, thick=0.95, tip=0.62, root=0.95, flat=(sign, y, -size), across=10, steps=8)
        lock("thumb", [(-sign * size * 0.1, -size * 0.55, -size * 0.25), (-sign * size * 0.35, -size * 1.0, -size * 0.75), (-sign * size * 0.42, -size * 1.05, -size * 1.25)], size * 0.44, m, parent, thick=0.95, tip=0.65, root=0.9, flat=(sign, 0, -size), across=10, steps=8)


def shoes(doll, material, sole=None, size=0.070, tall=0.0):
    """Rounded shoes; tall: height of a boot shaft in metres."""
    for side in "lr":
        parent, ground = doll["foot_" + side], -doll["ankle"]
        loft("shoe", [((0, -size * 0.42, ground + 0.004), size * 0.60, size * 1.02), ((0, -size * 0.42, ground + size * 0.25), size * 0.66, size * 1.18), ((0, -size * 0.32, ground + size * 0.62), size * 0.58, size * 0.98),
                      ((0, -size * 0.05, ground + size * 0.98), size * 0.48, size * 0.58), ((0, 0, ground + size * 1.25), size * 0.46, size * 0.50)], material, parent)
        loft("sole", [((0, -size * 0.42, ground), size * 0.66, size * 1.20), ((0, -size * 0.42, ground + size * 0.16), size * 0.69, size * 1.23)], sole or material, parent, levels=0)
        if tall:
            loft("shaft", [((0, 0, ground + size), size * 0.50, size * 0.54), ((0, 0, tall * 0.5), size * 0.56, size * 0.58), ((0, 0, tall), size * 0.60, size * 0.62)], material, doll["foot_" + side])


def robe(doll, material, trim=None, belt=None, collar="cross", inner=None, hem=0.035, flare=1.0, folds=9, waist=0.30, belt_width=0.05):
    """A fitted top with a long skirt that hangs from the waist and swings: robes, dresses and coats. hem: height of its edge above the floor in metres; flare: 0.7 narrow ... 1.5 wide;
    waist: height of the belt as a share of the torso; collar: "cross" (left over right), "round" or "none"; trim: material of collar and hem; inner: of the collar beneath. Returns the
    joint of the skirt."""
    top, neck, w, torso = doll["shoulder_z"], doll["neck_z"], doll["shoulder_width"], doll["torso"]
    z0, q = neck * waist, 1 - 0.27 * doll["slender"]          # q: the waist drawn in
    loft("bodice", [((0, 0, z0 - 0.03), w * q * 1.02, w * q * 0.86), ((0, 0, z0 + 0.03), w * q * 1.00, w * q * 0.84), ((0, -0.004, z0 + (top - z0) * 0.55), w * 1.14, w * 0.95), ((0, 0, top - 0.012), w * 1.18, w * 0.84),
                    ((0, 0, top + 0.022), w * 0.92, w * 0.70), ((0, 0.004, neck - 0.012), w * 0.60, w * 0.56), ((0, 0.006, neck + 0.012), w * 0.50, w * 0.48)], material, torso, around=40)
    skirt = joint("skirt", (0, 0, z0), torso)
    low = -(z0 + doll["hip_z"]) + hem
    fold = lambda i, a: 1 + 0.055 * min(1.0, i / 4) * math.sin(a * folds + 0.7 * math.sin(a * 2)) + 0.012 * i / 6 * math.sin(a * 5 + 1)
    rings = [((0, 0.004 * i, low * i / 6), w * (1.04 * q + (0.42 + 0.78 * flare) * (i / 6) ** 0.8), w * (0.88 * q + (0.56 + 0.78 * flare) * (i / 6) ** 0.8)) for i in range(7)]
    loft("skirt", rings, material, skirt, around=108, wave=fold, close=False)
    if trim:
        (c, rx, ry), (c2, rx2, ry2) = rings[-1], rings[-2]
        edge = [((0, c[1] + (c2[1] - c[1]) * k, c[2] + (c2[2] - c[2]) * k), (rx + (rx2 - rx) * k) * 1.012, (ry + (ry2 - ry) * k) * 1.012) for k in (0.0, 0.16, 0.32)]
        loft("hem", edge, trim, skirt, around=108, wave=lambda i, a: fold(6, a), close=False)
    if belt:
        loft("belt", [((0, 0, z0 - belt_width * 0.5), w * q * 1.10, w * q * 0.95), ((0, 0, z0 - belt_width * 0.3), w * q * 1.15, w * q * 0.99), ((0, 0, z0 + belt_width * 0.3), w * q * 1.13, w * q * 0.97), ((0, 0, z0 + belt_width * 0.5), w * q * 1.07, w * q * 0.92)],
             belt, torso, around=40)
    if collar == "round":
        loft("collar", [((0, 0.002, neck - 0.030), w * 0.76, w * 0.68), ((0, 0.003, neck - 0.012), w * 0.70, w * 0.64), ((0, 0.004, neck + 0.010), w * 0.60, w * 0.56)], trim or material, torso, around=40)
    if collar == "cross":
        for layer, m in ((0, inner), (1, trim or material)):
            for sign in (-1, 1):
                if m:
                    out, shift = 0.004 * layer + (0.004 if sign > 0 else 0), 0.016 * (1 - layer)
                    path = [(sign * w * 0.50, w * 0.30, neck + 0.014), (sign * (w * 0.60 - shift), -w * 0.18, neck - 0.004 + shift), (sign * (w * 0.36 - shift), -w * 0.80 - out, top - 0.020 + shift),
                            (-sign * w * 0.16, -w * 1.00 - out, z0 + (top - z0) * 0.55 + shift), (-sign * w * q * 0.72, -w * q * 0.72 - out, z0 + 0.035), (-sign * w * q * 0.98, -w * q * 0.36 - out, z0 - 0.015)]
                    lock("collar", path, w * 0.40, m, torso, thick=0.20, tip=0.8, root=0.9, flat=(0, w * 0.4, z0 + (top - z0) * 0.5), across=12, steps=26)
    return skirt


def sleeves(doll, material, trim=None, width=0.060, inner=None):
    """Both arms of a garment. width: half width of the opening at the wrist in metres: 0.034 fitted, 0.06 loose, 0.10 the wide sleeves of a scholar."""
    wide = width / 0.034
    for side in "lr":
        r = 0.040
        limb_tube("sleeve", doll, "arm_" + side, doll["arm_length"], r, r * (0.92 + 0.10 * wide), material)
        n, l, start = 7, doll["fore_length"], r * (0.92 + 0.10 * wide)
        rings = [((0, 0, start * 0.6), start * 0.6, start * 0.6)]
        rings += [((0, (width - r) * 0.55 * (i / n) ** 1.4, -l * 0.98 * i / n), start + (width * 0.62 - start) * (i / n) ** 1.3 if wide > 1.3 else start + (width - start) * i / n, start + (width - start) * (i / n) ** 1.3) for i in range(n + 1)]
        loft("sleeve", rings, material, doll["fore_" + side], around=36, close=False)
        (c, rx, ry), (c2, rx2, ry2) = rings[-1], rings[-2]
        loft("lining", [(c, rx * 0.97, ry * 0.97), ((c[0], c[1] * 0.85, c[2] + l * 0.22), rx * 0.80, ry * 0.76), ((c[0], c[1] * 0.5, c[2] + l * 0.55), start * 0.70, start * 0.70), ((0, 0, c[2] + l * 0.60), start * 0.35, start * 0.35), ((0, 0, c[2] + l * 0.62), 0.0004, 0.0004)], inner or trim or material, doll["fore_" + side], around=36, close=False)
        if trim:
            loft("cuff", [(c, rx * 1.05, ry * 1.04), ((c[0], (c[1] + c2[1]) / 2, (c[2] + c2[2]) / 2), (rx + rx2) * 0.525, (ry + ry2) * 0.52), (c2, rx2 * 1.03, ry2 * 1.03)], trim, doll["fore_" + side], around=36, close=False)


def trousers(doll, material, width=0.048, under_robe=False):
    """Both legs. under_robe: only the part that can show below a long robe, so that no knee comes through the cloth."""
    for side in "lr":
        if under_robe:
            half = doll["shin_length"] * 0.5
            limb_tube("trouser", doll, "shin_" + side, half, width * 0.72, width * 0.78, material, start=-half)
            continue
        limb_tube("trouser", doll, "leg_" + side, doll["thigh_length"], width, width * 0.9, material)
        limb_tube("trouser", doll, "shin_" + side, doll["shin_length"], width * 0.9, width * 0.8, material)
