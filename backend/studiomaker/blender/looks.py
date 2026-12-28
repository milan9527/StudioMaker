# The looks of 3D dramas. The same figures and sets become an anime drawing, an animated feature film, clay or felt: LOOK is set in front of the engine, make_doll() reads the face and
# head from FACES, and film() calls dress(), which gives every material of the shot, whoever wrote it, the substance of the look. The sandbox rules of puppet.py apply.
# face: eyes "print" (large drawn eyes) or "bead" (small glossy beads); eye: their size; nose: height of a modelled nose; slim: how much the face narrows; step: pictures per second of
# the acting (0 = every frame); blur: whether the lens has depth of field.
FACES = {
    "figure": {"face": "print", "eye": 1.0, "nose": 0.0, "slim": 0.0, "step": 0, "blur": True},
    "toon": {"face": "print", "eye": 0.92, "nose": 0.022, "slim": 0.06, "step": 12, "blur": False},
    "ink": {"face": "print", "eye": 0.90, "nose": 0.022, "slim": 0.06, "step": 12, "blur": False},
    "film": {"face": "print", "eye": 0.84, "nose": 0.075, "slim": 0.03, "step": 0, "blur": True},
    "clay": {"face": "bead", "eye": 1.0, "nose": 0.085, "slim": 0.0, "step": 12, "blur": True},
    "felt": {"face": "bead", "eye": 1.0, "nose": 0.060, "slim": 0.0, "step": 12, "blur": True},
}
FACE = FACES[LOOK]


def joined(nodes, links, kind, a, b, operation=None):
    """A maths node on two sockets or numbers."""
    n = nodes.new(kind)
    if operation:
        n.operation = operation
    for i, value in enumerate((a, b)):
        if value is None:
            continue
        if isinstance(value, (int, float, tuple)):
            n.inputs[i].default_value = value
        else:
            links.new(value, n.inputs[i])
    return n


def surface_of(m):
    """(nodes, links, Principled node, socket or None that feeds its colour) of a material, or None."""
    if not m.use_nodes or not m.node_tree:
        return None
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not b or not next((n for n in nodes if n.type == "OUTPUT_MATERIAL"), None):
        return None
    fed = b.inputs["Base Color"].links
    return nodes, links, b, (fed[0].from_socket if len(fed) else None)


def cel(m, level, own=True):
    """Flat colours in two tones with a crisp highlight; the light always falls from the upper left of the picture, as animators paint it."""
    found = surface_of(m)
    if not found:
        return
    nodes, links, b, fed = found
    glow = b.inputs["Emission Strength"].default_value
    if glow > 1.0 or b.inputs["Transmission Weight"].default_value > 0.3:
        return
    printed = m.name.endswith("print")
    skin, shiny = " skin" in m.name, b.inputs["Roughness"].default_value < 0.62 or b.inputs["Metallic"].default_value > 0.4
    base = nodes.new("ShaderNodeMix")
    base.data_type = "RGBA"
    base.inputs[0].default_value = 0.0
    if fed:
        links.new(fed, base.inputs[6])
    else:
        base.inputs[6].default_value = b.inputs["Base Color"].default_value
    color = base.outputs[2]
    if LOOK == "ink":                 # pigment is thinned with ink: greys, with what is strongly coloured still showing
        thin = nodes.new("ShaderNodeHueSaturation")
        thin.inputs["Saturation"].default_value, thin.inputs["Value"].default_value = (0.92, 1.0) if printed or skin else (0.70, 0.92) if own else (0.42, 1.25)
        links.new(color, thin.inputs["Color"])
        color = thin.outputs[0]
    if not printed:
        turn, geometry = nodes.new("ShaderNodeVectorTransform"), nodes.new("ShaderNodeNewGeometry")
        turn.vector_type, turn.convert_from, turn.convert_to = "NORMAL", "WORLD", "CAMERA"
        links.new(geometry.outputs["Normal"], turn.inputs[0])
        lit = joined(nodes, links, "ShaderNodeVectorMath", turn.outputs[0], (-0.46, 0.60, -0.65), "DOT_PRODUCT").outputs["Value"]
        if LOOK == "ink":             # the edge of a wash runs unevenly into the paper
            place, run = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeTexNoise")
            run.inputs["Scale"].default_value, run.inputs["Detail"].default_value = 9.0 if own else 2.5, 5.0
            links.new(place.outputs["Object"], run.inputs["Vector"])
            uneven = joined(nodes, links, "ShaderNodeMath", run.outputs[0], None, "MULTIPLY_ADD")
            uneven.inputs[1].default_value = 0.10 if skin else 0.95
            uneven.inputs[2].default_value = -0.05 if skin else -0.475
            lit = joined(nodes, links, "ShaderNodeMath", lit, uneven.outputs[0], "ADD").outputs[0]
        edge = nodes.new("ShaderNodeMapRange")
        edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = (-0.22, -0.18) if skin else (0.22, 0.27)
        if LOOK == "ink" and not skin:
            edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = 0.02, 0.42
        links.new(lit, edge.inputs["Value"])
        dark = nodes.new("ShaderNodeMix")
        dark.data_type, dark.blend_type = "RGBA", "MULTIPLY"
        dark.inputs[0].default_value = 1.0
        links.new(color, dark.inputs[6])
        dark.inputs[7].default_value = (0.93, 0.76, 0.76, 1) if skin else (0.34, 0.34, 0.40, 1) if LOOK == "ink" else (0.52, 0.46, 0.62, 1)
        tone = nodes.new("ShaderNodeMix")
        tone.data_type = "RGBA"
        links.new(edge.outputs[0], tone.inputs[0])
        links.new(dark.outputs[2], tone.inputs[6])
        links.new(color, tone.inputs[7])
        color = tone.outputs[2]
        if shiny and not skin and LOOK == "toon":
            gleam = joined(nodes, links, "ShaderNodeVectorMath", turn.outputs[0], (-0.24, 0.46, -0.855), "DOT_PRODUCT").outputs["Value"]
            spot = nodes.new("ShaderNodeMapRange")
            spot.inputs["From Min"].default_value, spot.inputs["From Max"].default_value, spot.inputs["To Max"].default_value = 0.972, 0.980, 0.42
            links.new(gleam, spot.inputs["Value"])
            bright = nodes.new("ShaderNodeMix")
            bright.data_type, bright.blend_type = "RGBA", "SCREEN"
            links.new(spot.outputs[0], bright.inputs[0])
            links.new(color, bright.inputs[6])
            bright.inputs[7].default_value = (0.75, 0.80, 0.95, 1)
            color = bright.outputs[2]
    # Mostly painted light, a little of the light of the scene, so that a red lamp or a dark room is still felt
    links.new(color, b.inputs["Emission Color"])
    links.new(color, b.inputs["Base Color"])
    b.inputs["Emission Strength"].default_value = level * (0.80 if printed else 0.72)
    b.inputs["Roughness"].default_value = 1.0
    for name in ("Specular IOR Level", "Metallic", "Coat Weight", "Sheen Weight", "Subsurface Weight"):
        b.inputs[name].default_value = 0.0


def relief(m, size, strength, wool=False, steps=()):
    """Clay with dents and fingerprints, or matted wool. steps: frames at which the surface was touched again between two pictures."""
    found = surface_of(m)
    if not found or m.name.endswith("print"):
        return
    nodes, links, b, fed = found
    if b.inputs["Emission Strength"].default_value > 1.0 or b.inputs["Transmission Weight"].default_value > 0.3 or b.inputs["Metallic"].default_value > 0.6 and not wool or "bead" in m.name:
        return
    place, coarse, fine = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeTexNoise")
    coarse.noise_dimensions = "4D"
    coarse.inputs["Scale"].default_value, fine.inputs["Scale"].default_value = 26.0 / size, (420.0 if wool else 150.0) / size
    coarse.inputs["Detail"].default_value, fine.inputs["Detail"].default_value = 2.0, 6.0 if wool else 3.0
    fine.inputs["Distortion"].default_value = 1.6 if wool else 0.5
    for n in (coarse, fine):
        links.new(place.outputs["Object"], n.inputs["Vector"])
    both = joined(nodes, links, "ShaderNodeMath", coarse.outputs[0], None, "MULTIPLY_ADD")
    both.inputs[1].default_value = 0.5 if wool else 2.2
    links.new(fine.outputs[0], both.inputs[2])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = strength, 0.004 * size
    links.new(both.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs[0], b.inputs["Normal"])
    for i, frame in enumerate(steps):
        coarse.inputs["W"].default_value = 0.035 * ((i * 7) % 5)
        coarse.inputs["W"].keyframe_insert("default_value", frame=frame)
    if steps:
        for curve in m.node_tree.animation_data.action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = "CONSTANT"
    if wool:                         # fibres of slightly different colour
        vary = nodes.new("ShaderNodeHueSaturation")
        spread = nodes.new("ShaderNodeMapRange")
        spread.inputs["From Min"].default_value, spread.inputs["From Max"].default_value, spread.inputs["To Min"].default_value, spread.inputs["To Max"].default_value = 0.3, 0.7, 0.74, 1.22
        links.new(fine.outputs[0], spread.inputs["Value"])
        links.new(spread.outputs[0], vary.inputs["Value"])
        if fed:
            links.new(fed, vary.inputs["Color"])
        else:
            vary.inputs["Color"].default_value = b.inputs["Base Color"].default_value
        links.new(vary.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 1.0 if wool else max(0.52, min(0.68, b.inputs["Roughness"].default_value))
    b.inputs["Sheen Weight"].default_value = 0.22 if wool else 0.0
    b.inputs["Coat Weight"].default_value = b.inputs["Metallic"].default_value = 0.0
    b.inputs["Specular IOR Level"].default_value = 0.1 if wool else 0.38
    b.inputs["Subsurface Weight"].default_value = 0.0 if wool else 0.12
    b.inputs["Subsurface Radius"].default_value = (0.02, 0.012, 0.008)


def fine(m, hair):
    """Combed strands on hair, a weave on cloth: what a feature film shows when the camera comes close."""
    found = surface_of(m)
    if not found or m.name.endswith("print") or "bead" in m.name:
        return
    nodes, links, b, fed = found
    if b.inputs["Emission Strength"].default_value > 1.0 or b.inputs["Transmission Weight"].default_value > 0.3 or b.inputs["Metallic"].default_value > 0.4:
        return
    skin, cloth = " skin" in m.name, b.inputs["Roughness"].default_value >= 0.7
    if not (hair or skin or cloth):
        return
    bump = nodes.new("ShaderNodeBump")
    if hair:
        across, lines, vary, spread = nodes.new("ShaderNodeAttribute"), nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeHueSaturation"), nodes.new("ShaderNodeMapRange")
        across.attribute_name = "strand"
        lines.noise_dimensions = "1D"
        lines.inputs["Scale"].default_value, lines.inputs["Detail"].default_value = 34.0, 3.0
        links.new(across.outputs["Fac"], lines.inputs["W"])
        links.new(lines.outputs[0], bump.inputs["Height"])
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.55, 0.0035
        spread.inputs["From Min"].default_value, spread.inputs["From Max"].default_value, spread.inputs["To Min"].default_value, spread.inputs["To Max"].default_value = 0.3, 0.7, 0.62, 1.30
        links.new(lines.outputs[0], spread.inputs["Value"])
        links.new(spread.outputs[0], vary.inputs["Value"])
        vary.inputs["Color"].default_value = b.inputs["Base Color"].default_value
        links.new(vary.outputs[0], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value, b.inputs["Sheen Weight"].default_value = 0.44, 0.0
    else:
        place, grain = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeTexNoise")
        links.new(place.outputs["Object"], grain.inputs["Vector"])
        grain.inputs["Scale"].default_value, grain.inputs["Detail"].default_value = 260.0 if skin else 520.0, 3.0
        links.new(grain.outputs[0], bump.inputs["Height"])
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = (0.10, 0.0006) if skin else (0.50, 0.0011)
        if skin:
            b.inputs["Subsurface Weight"].default_value, b.inputs["Emission Strength"].default_value, b.inputs["Roughness"].default_value = 0.35, 0.05, 0.46
            b.inputs["Subsurface Radius"].default_value = (0.055, 0.020, 0.010)
        else:
            b.inputs["Sheen Weight"].default_value = 0.08
    links.new(bump.outputs[0], b.inputs["Normal"])


def fuzz(o, bare=None, length=0.0040, density=52000):
    """Fine fibres standing off a felted part. bare(point) -> True where none may grow, as over the eyes and the mouth."""
    corners = [Vector(c) for c in o.bound_box]
    size = [max(c[i] for c in corners) - min(c[i] for c in corners) for i in range(3)]
    around = 2 * (size[0] * size[1] + size[1] * size[2] + size[0] * size[2])
    area = sum(f.area for f in o.data.polygons)
    if sorted(size)[1] < 0.035 or area < 0.30 * around:            # small things, piping and trims stay clean
        return
    count = int(min(26000, max(60, density * area)))
    grown = o.modifiers.new("Fuzz", "PARTICLE_SYSTEM")
    s = grown.particle_system.settings
    s.type, s.count, s.hair_length, s.hair_step = "HAIR", count, length, 3
    s.use_advanced_hair = True
    s.brownian_factor, s.factor_random, s.normal_factor, s.tangent_factor = 0.006, 0.006, 0.004, 0.005
    s.root_radius, s.tip_radius, s.radius_scale = 0.5, 0.1, 0.0011
    s.length_random = 0.7
    if bare:
        group = o.vertex_groups.new(name="Fuzz")
        group.add([v.index for v in o.data.vertices if not bare(v.co)], 1.0, "REPLACE")
        grown.particle_system.vertex_group_density = "Fuzz"


def dress(fill=1.0):
    """Give everything in the shot the substance of the look. Called once by film(), when all characters, places and props exist."""
    if LOOK == "figure":
        return
    theirs = {m.name for p in PUPPETS.values() for o in [p["root"]] + list(p["root"].children_recursive) if o.type == "MESH" for m in o.data.materials if m}
    touched = [0.5 + i * kit.FPS / 12 * 2 for i in range(int(DURATION * 6) + 1)]
    for m in list(bpy.data.materials):
        own = m.name in theirs
        if LOOK in ("toon", "ink"):
            cel(m, (0.30 + 0.70 * fill) * (1.0 if own else 0.55 if LOOK == "toon" else 0.80), own)
        if LOOK == "film" and own:
            fine(m, "hair" in m and m["hair"] == 1)
        if LOOK == "clay":
            relief(m, 1.0 if own else 2.2, 0.46 if own else 0.75, steps=touched if own else ())
        if LOOK == "felt":
            relief(m, 1.0 if own else 1.8, 0.75, wool=True)
    if LOOK == "felt":
        for p in PUPPETS.values():
            for o in p["root"].children_recursive:
                if o.type == "MESH" and not any(word in o.name for word in ("iris", "shine", "bead", "brow", "lid", "closed", "lips", "inside", "tongue", "teeth", "edge", "cheek", "glow", "nose", "tear", "sweat", "line")):
                    middle, size = p.get("middle"), p.get("size", 0.5)
                    face = lambda v, m=middle, q=size: v.y < 0 and abs(v.x) < 0.36 * q and -0.46 * q < v.z - m.z < 0.17 * q
                    fuzz(o, face if o.name.startswith(p["name"] + " skull") and middle else None)


def grain_of(name, size, depth):
    """A cloud texture for the compositor."""
    t = bpy.data.textures.new(name, "CLOUDS")
    t.noise_scale, t.noise_depth, t.noise_basis = size, depth, "ORIGINAL_PERLIN"
    return t


def paper(nodes, links, source, picture, near=5.5, far=34.0):
    """Ink on rice paper: the distance dissolves into the white of the sheet, whose fibres show everywhere."""
    sheet = (1.55, 1.44, 1.24, 1)
    away = joined(nodes, links, "CompositorNodeMath", source.outputs["Depth"], near, "SUBTRACT").outputs[0]
    haze = joined(nodes, links, "CompositorNodeMath", away, 1 / (far - near), "MULTIPLY")
    haze.use_clamp = True
    cloud = nodes.new("CompositorNodeTexture")
    cloud.texture = grain_of("mist", 0.55, 4)
    drift = joined(nodes, links, "CompositorNodeMath", cloud.outputs["Value"], None, "MULTIPLY_ADD")
    drift.inputs[1].default_value, drift.inputs[2].default_value = 0.9, 0.35
    veil = joined(nodes, links, "CompositorNodeMath", haze.outputs[0], drift.outputs[0], "MULTIPLY")
    veil.use_clamp = True
    faded = nodes.new("CompositorNodeMixRGB")
    links.new(joined(nodes, links, "CompositorNodeMath", veil.outputs[0], 0.80, "MULTIPLY").outputs[0], faded.inputs[0])
    links.new(picture, faded.inputs[1])
    faded.inputs[2].default_value = sheet
    fibres, press = nodes.new("CompositorNodeTexture"), nodes.new("CompositorNodeMapRange")
    fibres.texture = grain_of("fibres", 0.012, 2)
    links.new(fibres.outputs["Value"], press.inputs[0])
    press.inputs[1].default_value, press.inputs[2].default_value, press.inputs[3].default_value, press.inputs[4].default_value = 0.25, 0.75, 0.88, 1.06
    laid = nodes.new("CompositorNodeMixRGB")
    laid.blend_type = "MULTIPLY"
    laid.inputs[0].default_value = 1.0
    links.new(faded.outputs[0], laid.inputs[1])
    links.new(press.outputs[0], laid.inputs[2])
    return laid.outputs[0]


def outlines(nodes, links, source, picture, weight=1):
    """Ink lines where surfaces turn away or lie in front of others."""
    layer = bpy.context.scene.view_layers[0]
    layer.use_pass_normal = layer.use_pass_z = True

    def ramp(value, low, high):
        moved = joined(nodes, links, "CompositorNodeMath", value, low, "SUBTRACT")
        out = joined(nodes, links, "CompositorNodeMath", moved.outputs[0], 1 / (high - low), "MULTIPLY")
        out.use_clamp = True
        return out.outputs[0]

    def edges(socket):
        f = nodes.new("CompositorNodeFilter")
        f.filter_type = "SOBEL"
        links.new(socket, f.inputs["Image"])
        grey = nodes.new("CompositorNodeRGBToBW")
        links.new(f.outputs[0], grey.inputs[0])
        return grey.outputs[0]

    near = joined(nodes, links, "CompositorNodeMath", source.outputs["Depth"], 60.0, "MINIMUM")
    even = joined(nodes, links, "CompositorNodeMath", near.outputs[0], 2.0, "LOGARITHM")
    lines = joined(nodes, links, "CompositorNodeMath", ramp(edges(even.outputs[0]), 0.10, 0.22), ramp(edges(source.outputs["Normal"]), 0.95, 1.55), "MAXIMUM").outputs[0]
    if weight > 1:
        thick = nodes.new("CompositorNodeDilateErode")
        thick.distance = weight - 1
        links.new(lines, thick.inputs[0])
        lines = thick.outputs[0]
    smooth = nodes.new("CompositorNodeAntiAliasing")          # drawn lines, not stairs
    smooth.threshold, smooth.contrast_limit, smooth.corner_rounding = 0.1, 0.2, 0.25
    links.new(lines, smooth.inputs[0])
    if LOOK == "ink":                 # a brush: thick, and dry in places
        fat, blot = nodes.new("CompositorNodeDilateErode"), nodes.new("CompositorNodeTexture")
        fat.distance = 1
        links.new(smooth.outputs[0], fat.inputs[0])
        blot.texture = grain_of("brush", 0.22, 4)
        wet = ramp(blot.outputs["Value"], 0.30, 0.50)
        smooth = joined(nodes, links, "CompositorNodeMath", fat.outputs[0], joined(nodes, links, "CompositorNodeMath", wet, 0.62, "MAXIMUM").outputs[0], "MULTIPLY")
    soft = joined(nodes, links, "CompositorNodeMath", smooth.outputs[0], 0.88, "MULTIPLY").outputs[0]
    inked = nodes.new("CompositorNodeMixRGB")
    links.new(soft, inked.inputs[0])
    links.new(picture, inked.inputs[1])
    inked.inputs[2].default_value = (0.016, 0.008, 0.012, 1)
    return inked.outputs[0]
