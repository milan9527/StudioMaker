"""Scene kit for photorealistic shots. Runs inside Blender; model-written scripts call these helpers.

Units are metres, +Z is up, and times are seconds from the start of the shot.
"""
import json
import math
import random
from pathlib import Path

import bpy
from mathutils import Vector

ASSETS = Path("/opt/assets3d")
CATALOG = json.loads((Path(__file__).parent / "assets.json").read_text())
FONTS = {False: "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
         True: "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"}
FPS = 24.0          # set by run.py
_templates = {}     # (asset, variant) -> list of (mesh object, matrix relative to the item's base centre)
_materials = {}


def _frame(t):
    return 1 + t * FPS


def _collection():
    return bpy.context.scene.collection


def _link(obj):
    _collection().objects.link(obj)
    return obj


def _vec(v):
    return Vector((v[0], v[1], v[2] if len(v) > 2 else 0.0))


def _require(kind, name):
    if name not in CATALOG[kind]:
        raise ValueError(f"unknown {kind[:-1]} '{name}'; use a name from the catalog")


# ---------------------------------------------------------------- light and environment
def world(hdri, strength=1.0, rotation=0.0, background=None):
    """Light the scene with a photographed HDRI. background: None shows the photo, or an (r, g, b) backdrop."""
    _require("hdris", hdri)
    scene = bpy.context.scene
    w = scene.world = bpy.data.worlds.new("World")
    w.use_nodes = True
    nodes, links = w.node_tree.nodes, w.node_tree.links
    bg = nodes["Background"]
    bg.inputs["Strength"].default_value = strength
    env = nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(ASSETS / "hdris" / f"{hdri}.hdr"), check_existing=True)
    coord, mapping = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value[2] = math.radians(rotation)
    links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    links.new(env.outputs["Color"], bg.inputs["Color"])
    if background is not None:
        flat, path, mix = nodes.new("ShaderNodeBackground"), nodes.new("ShaderNodeLightPath"), nodes.new("ShaderNodeMixShader")
        flat.inputs["Color"].default_value = (*background[:3], 1)
        links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
        links.new(bg.outputs[0], mix.inputs[1])
        links.new(flat.outputs[0], mix.inputs[2])
        links.new(mix.outputs[0], nodes["World Output"].inputs["Surface"])


def _aim(obj, target):
    obj.rotation_euler = (_vec(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def softbox(location, target=(0, 0, 0), size=1.0, power=200.0, color=(1, 1, 1)):
    """Rectangular studio light aimed at target; power in watts."""
    data = bpy.data.lights.new("Softbox", "AREA")
    data.energy, data.size, data.color = power, size, color[:3]
    obj = _link(bpy.data.objects.new("Softbox", data))
    obj.location = location
    obj.visible_camera = False
    _aim(obj, target)
    return obj


def lamp(location, power=40.0, color=(1, 0.72, 0.42), radius=0.04):
    """Small warm point light: bulbs, candles, fires."""
    data = bpy.data.lights.new("Lamp", "POINT")
    data.energy, data.shadow_soft_size, data.color = power, radius, color[:3]
    obj = _link(bpy.data.objects.new("Lamp", data))
    obj.location = location
    return obj


def sun(elevation=35.0, azimuth=45.0, strength=3.0, color=(1, 0.95, 0.88), softness=0.6):
    """Directional sunlight; angles in degrees, softness is the angular size of the disc."""
    data = bpy.data.lights.new("Sun", "SUN")
    data.energy, data.angle, data.color = strength, math.radians(softness), color[:3]
    obj = _link(bpy.data.objects.new("Sun", data))
    e, a = math.radians(elevation), math.radians(azimuth)
    obj.location = (math.cos(e) * math.sin(a) * 10, -math.cos(e) * math.cos(a) * 10, math.sin(e) * 10)
    _aim(obj, (0, 0, 0))
    return obj


# ---------------------------------------------------------------- materials
def _principled(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    return mat, mat.node_tree.nodes["Principled BSDF"]


def surface(texture, tile=1.0, tint=None, roughness=None, bump=1.0):
    """Scanned material from the catalog, box-projected in object space. tile: metres covered by one repeat."""
    _require("textures", texture)
    key = (texture, tile, tuple(tint) if tint else None, roughness, bump)
    if key in _materials:
        return _materials[key]
    mat, bsdf = _principled(texture)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    coord, mapping = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1 / tile,) * 3
    links.new(coord.outputs["Object"], mapping.inputs["Vector"])

    def image(kind):
        path = ASSETS / "textures" / texture / f"{kind}.jpg"
        if not path.exists():
            return None
        node = nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(path), check_existing=True)
        node.image.colorspace_settings.name = "sRGB" if kind == "diff" else "Non-Color"
        node.projection, node.projection_blend = "BOX", 0.2
        links.new(mapping.outputs["Vector"], node.inputs["Vector"])
        return node

    diff, rough, relief = image("diff"), image("rough"), image("disp")
    color = diff.outputs["Color"]
    if tint:
        mix = nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        links.new(color, mix.inputs[6])
        mix.inputs[7].default_value = (*tint[:3], 1)
        color = mix.outputs[2]
    links.new(color, bsdf.inputs["Base Color"])
    if roughness is not None:
        bsdf.inputs["Roughness"].default_value = roughness
    elif rough:
        links.new(rough.outputs["Color"], bsdf.inputs["Roughness"])
    if relief:
        height = nodes.new("ShaderNodeBump")
        height.inputs["Strength"].default_value = 0.5 * bump
        height.inputs["Distance"].default_value = 0.02 * tile
        links.new(relief.outputs["Color"], height.inputs["Height"])
        links.new(height.outputs["Normal"], bsdf.inputs["Normal"])
    _materials[key] = mat
    return mat


def paint(color, roughness=0.4, coat=0.0, metallic=0.0, bump=0.0, bump_scale=40.0):
    """Plain solid material: plastic, ceramic (coat=1), painted metal, rubber. Fine bump avoids a CG look."""
    mat, bsdf = _principled("Paint")
    bsdf.inputs["Base Color"].default_value = (*color[:3], 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Coat Weight"].default_value = coat
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = bump_scale
    noise.inputs["Detail"].default_value = 6
    coord = nodes.new("ShaderNodeTexCoord")
    links.new(coord.outputs["Object"], noise.inputs["Vector"])
    ramp = nodes.new("ShaderNodeMapRange")  # slight roughness variation, as on any handled object
    ramp.inputs["To Min"].default_value = max(0.0, roughness - 0.06)
    ramp.inputs["To Max"].default_value = min(1.0, roughness + 0.06)
    links.new(noise.outputs["Fac"], ramp.inputs["Value"])
    links.new(ramp.outputs["Result"], bsdf.inputs["Roughness"])
    if bump:
        node = nodes.new("ShaderNodeBump")
        node.inputs["Strength"].default_value = bump
        node.inputs["Distance"].default_value = 0.002
        links.new(noise.outputs["Fac"], node.inputs["Height"])
        links.new(node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


METALS = {"steel": ((0.56, 0.57, 0.58), 0.28), "chrome": ((0.8, 0.8, 0.82), 0.05), "gold": ((1.0, 0.70, 0.29), 0.16),
          "copper": ((0.93, 0.50, 0.35), 0.2), "brass": ((0.83, 0.62, 0.28), 0.22), "black": ((0.03, 0.03, 0.035), 0.3),
          "titanium": ((0.38, 0.36, 0.34), 0.32)}


def metal(kind="steel", roughness=None):
    color, default = METALS[kind]
    return paint(color, default if roughness is None else roughness, metallic=1.0)


def glass(color=(1, 1, 1), roughness=0.0, ior=1.45):
    """Clear glass; give glass objects real wall thickness (Solidify modifier)."""
    mat, bsdf = _principled("Glass")
    bsdf.inputs["Base Color"].default_value = (*color[:3], 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Transmission Weight"].default_value = 1.0
    return mat


def liquid(color=(0.25, 0.09, 0.02), clear=False):
    """Opaque drinks such as coffee or milk by default; clear=True for tea, juice, wine or water."""
    if clear:
        return glass(color, 0.0, 1.33)
    mat, bsdf = _principled("Liquid")
    bsdf.inputs["Base Color"].default_value = (*color[:3], 1)
    bsdf.inputs["Roughness"].default_value = 0.06
    bsdf.inputs["IOR"].default_value = 1.33
    return mat


def glow(color=(1, 0.8, 0.5), strength=5.0):
    """Light-emitting surface: screens, neon, filaments, windows at night."""
    mat, bsdf = _principled("Glow")
    bsdf.inputs["Base Color"].default_value = (0, 0, 0, 1)
    bsdf.inputs["Emission Color"].default_value = (*color[:3], 1)
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def apply(obj, material):
    """Replace every material on an object, or on all parts of an asset."""
    for part in [obj, *obj.children_recursive]:
        if hasattr(part.data, "materials"):
            part.data.materials.clear()
            part.data.materials.append(material)
    return obj


# ---------------------------------------------------------------- ground, sets, water
def ground(material, size=30.0, z=0.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    obj = bpy.context.object
    obj.data.materials.append(material)
    return obj


def backdrop(color=(0.8, 0.8, 0.8), width=12.0, depth=3.0, height=6.0, roughness=0.6):
    """Seamless studio cyclorama: floor curving up into a wall behind the subject (wall at +Y = depth)."""
    curve = 1.2
    profile = [(-8.0, 0.0), (depth - curve, 0.0)]
    profile += [(depth - curve + curve * math.sin(a), curve - curve * math.cos(a))
                for a in (math.pi / 2 * i / 24 for i in range(1, 25))]
    profile.append((depth, height))
    verts = [(x, y, z) for y, z in profile for x in (-width / 2, width / 2)]
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(profile) - 1)]
    mesh = bpy.data.meshes.new("Backdrop")
    mesh.from_pydata(verts, [], faces)
    obj = _link(bpy.data.objects.new("Backdrop", mesh))
    mesh.materials.append(paint(color, roughness))
    return smooth(obj, 60)


def room(width=6.0, depth=5.0, height=2.8, wall=None, floor=None, window=True):
    """Interior: floor at z=0, back wall at +Y, side walls at +-X, open toward the camera (-Y).

    window=True cuts a large opening in the left (-X) wall, so sunlight or the HDRI streams in.
    """
    wall = wall or surface("painted_plaster_wall", 2.0)
    floor_obj = ground(floor or surface("wood_floor", 1.6), 1.0)
    floor_obj.scale = (width, depth + 6, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    floor_obj.location.y = -3

    def slab(x0, x1, y0, y1, z0, z1, mat):
        bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        obj = bpy.context.object
        obj.scale = (x1 - x0, y1 - y0, z1 - z0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obj.data.materials.append(mat)
        return obj

    x, y, t = width / 2, depth / 2, 0.15
    trim = paint((0.86, 0.85, 0.82), 0.45)
    slab(-x - t, x + t, y, y + t, 0, height, wall)
    slab(x, x + t, -y, y, 0, height, wall)
    slab(-x - t, x + t, -y, y + t, height, height + t, paint((0.85, 0.85, 0.83), 0.8))
    slab(-x, x, y - 0.015, y, 0, 0.1, trim)
    if window:
        y0, y1, z0, z1 = -1.2, 1.2, 0.7, height - 0.35
        slab(-x - t, -x, -y, y0, 0, height, wall)
        slab(-x - t, -x, y1, y, 0, height, wall)
        slab(-x - t, -x, y0, y1, 0, z0, wall)
        slab(-x - t, -x, y0, y1, z1, height, wall)
        for yy in (y0, 0.0, y1):
            slab(-x - 0.09, -x - 0.05, yy - 0.025, yy + 0.025, z0, z1, trim)
        for zz in (z0, (z0 + z1) / 2, z1):
            slab(-x - 0.09, -x - 0.05, y0, y1, zz - 0.025, zz + 0.025, trim)
        slab(-x - 0.02, -x + 0.12, y0 - 0.05, y1 + 0.05, z0 - 0.04, z0, trim)
    else:
        slab(-x - t, -x, -y, y, 0, height, wall)


def water(size=200.0, z=0.0, waves=0.35, scale=1.0, color=(0.01, 0.05, 0.07), speed=1.0):
    """Moving water surface; waves is ripple strength, scale the wavelength multiplier (1 = open lake)."""
    obj = ground(glass(color, 0.03, 1.33), size, z)
    mat = obj.data.materials[0]
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Transmission Weight"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.6
    coord, bump_in = nodes.new("ShaderNodeTexCoord"), None
    for wavelength, amount in ((2.2, 1.0), (0.6, 0.35), (0.17, 0.12)):
        noise = nodes.new("ShaderNodeTexNoise")
        noise.noise_dimensions = "4D"
        noise.inputs["Scale"].default_value = 1 / (wavelength * scale)
        noise.inputs["Detail"].default_value = 3
        links.new(coord.outputs["Object"], noise.inputs["Vector"])
        drive = noise.inputs["W"]
        for t in (0, 60):
            drive.default_value = t * 0.45 * speed / math.sqrt(wavelength)
            drive.keyframe_insert("default_value", frame=_frame(t))
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = min(1.0, waves * 1.5)
        bump.inputs["Distance"].default_value = 0.35 * amount * waves * scale
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        if bump_in:
            links.new(bump_in.outputs["Normal"], bump.inputs["Normal"])
        bump_in = bump
    links.new(bump_in.outputs["Normal"], bsdf.inputs["Normal"])
    for curve in mat.node_tree.animation_data.action.fcurves:
        for point in curve.keyframe_points:
            point.interpolation = "LINEAR"
    return obj


def terrain(material, size=60.0, height=4.0, scale=0.06, seed=0, flat_radius=6.0, z=0.0):
    """Rolling landscape, level within flat_radius of the origin so subjects can stand there."""
    from mathutils import noise
    n = 220
    offset = Vector((seed * 17.3, seed * 5.1, seed * 9.7))
    verts, faces = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = (i / n - 0.5) * size, (j / n - 0.5) * size
            h = noise.fractal(Vector((x * scale, y * scale, 0)) + offset, 1.0, 2.0, 6)
            blend = min(1.0, max(0.0, (math.hypot(x, y) - flat_radius) / (flat_radius + 1e-6)))
            fine = noise.fractal(Vector((x * 1.3, y * 1.3, 4)) + offset, 1.0, 2.0, 3) * 0.02
            verts.append((x, y, z + max(-0.3, h) * height * blend * blend + fine))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    mesh = bpy.data.meshes.new("Terrain")
    mesh.from_pydata(verts, [], faces)
    obj = _link(bpy.data.objects.new("Terrain", mesh))
    mesh.materials.append(material)
    return smooth(obj, 80)


# ---------------------------------------------------------------- scanned objects
def _bounds(objects):
    points = [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
    return (Vector([min(p[k] for p in points) for k in range(3)]), Vector([max(p[k] for p in points) for k in range(3)]))


def _load(name):
    """Import an asset once; split sets into items and keep them unlinked as instancing templates."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ASSETS / "models" / name / f"{name}.gltf"))
    bpy.context.view_layer.update()
    added = [o for o in bpy.data.objects if o not in before]
    items = [[o] for o in added if o.type == "MESH"]
    if CATALOG["models"][name].get("set"):  # items whose footprints overlap belong together
        merged = True
        while merged:
            merged = False
            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    (a0, a1), (b0, b1) = _bounds(items[i]), _bounds(items[j])
                    if all(a0[k] < b1[k] and b0[k] < a1[k] for k in (0, 1)):
                        items[i] += items.pop(j)
                        merged = True
                        break
                if merged:
                    break
        items.sort(key=lambda group: (round(_bounds(group)[0].x, 2), _bounds(group)[0].y))
    else:
        items = [[o for group in items for o in group]]
    for index, group in enumerate(items):
        low, high = _bounds(group)
        base = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
        parts = []
        for o in group:
            matrix = o.matrix_world.copy()
            matrix.translation -= base
            parts.append((o, matrix))
        _templates[(name, index)] = (parts, high - low)
    for o in added:
        for collection in list(o.users_collection):
            collection.objects.unlink(o)
    _templates[(name, "count")] = len(items)


def asset(name, location=(0, 0, 0), rotation=0.0, scale=1.0, height=None, variant=0):
    """Place a scanned object with its base centre at location. rotation: degrees about Z, or (x, y, z) degrees.

    Real-world size by default; height rescales it to that many metres. Returns an Empty that moves the whole object.
    """
    _require("models", name)
    if (name, "count") not in _templates:
        _load(name)
    parts, size = _templates[(name, variant % _templates[(name, "count")])]
    root = _link(bpy.data.objects.new(name, None))
    root.empty_display_size = 0.01
    root["size"] = tuple(size)
    for source, matrix in parts:
        part = source.copy()      # shares mesh data, so repeats cost almost no memory
        part.parent = None
        part.animation_data_clear()
        _link(part)
        part.parent = root
        part.matrix_parent_inverse.identity()
        part.matrix_basis = matrix
    if height:
        scale = height / max(size.z, 1e-6)
    root.scale = (scale,) * 3
    root.rotation_euler = [math.radians(r) for r in rotation] if hasattr(rotation, "__len__") else (0, 0, math.radians(rotation))
    root.location = location
    return root


def size_of(obj):
    """World-space (x, y, z) dimensions of an object or asset."""
    bpy.context.view_layer.update()
    low, high = _bounds([o for o in [obj, *obj.children_recursive] if o.type in {"MESH", "FONT", "CURVE"}])
    return tuple(high - low)


def scatter(names, count=50, radius=8.0, inner=1.0, center=(0, 0), scale=(0.8, 1.2), seed=1, on=None):
    """Strew assets randomly in a ring around center. on: a terrain/ground object to rest them on."""
    rng = random.Random(seed)
    names = [names] if isinstance(names, str) else list(names)
    bpy.context.view_layer.update()
    placed = []
    for _ in range(min(int(count), 600)):
        name = rng.choice(names)
        r, a = math.sqrt(rng.uniform(inner ** 2, radius ** 2)), rng.uniform(0, 2 * math.pi)
        x, y, z = center[0] + r * math.cos(a), center[1] + r * math.sin(a), 0.0
        if on:
            local = on.matrix_world.inverted() @ Vector((x, y, 500))
            hit, point, _, _ = on.ray_cast(local, Vector((0, 0, -1)))
            if not hit:
                continue
            z = (on.matrix_world @ point).z
        placed.append(asset(name, (x, y, z), rng.uniform(0, 360), rng.uniform(*scale), variant=rng.randrange(64)))
    return placed


# ---------------------------------------------------------------- modelling helpers
def smooth(obj, angle=35.0):
    """Smooth shading that keeps edges sharper than angle degrees."""
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.set_sharp_from_angle(angle=math.radians(angle))
    return obj


def bevel(obj, width=0.004, segments=3):
    """Round the edges; perfectly sharp edges are what makes CG look fake."""
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width, mod.segments, mod.limit_method = width, segments, "ANGLE"
    mod.harden_normals = False
    return smooth(obj, 40)


def box(size, location=(0, 0, 0), material=None, rounding=0.004, rotation=0.0):
    """Box with its base centre at location."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(location[0], location[1], location[2] + size[2] / 2))
    obj = bpy.context.object
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.rotation_euler.z = math.radians(rotation)
    if material:
        obj.data.materials.append(material)
    return bevel(obj, min(rounding, min(size) * 0.45)) if rounding else obj


def lathe(profile, location=(0, 0, 0), material=None, segments=96, thickness=0.0):
    """Turn a [(radius, z), ...] outline around the Z axis: cups, bottles, bowls, plates, lamps, planets."""
    verts, faces, n = [], [], segments
    for r, z in profile:
        for i in range(n):
            a = 2 * math.pi * i / n
            verts.append((max(r, 1e-5) * math.cos(a), max(r, 1e-5) * math.sin(a), z))
    for j in range(len(profile) - 1):
        for i in range(n):
            faces.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
    mesh = bpy.data.meshes.new("Lathe")
    mesh.from_pydata(verts, [], faces)
    obj = _link(bpy.data.objects.new("Lathe", mesh))
    obj.location = location
    if thickness:
        mod = obj.modifiers.new("Wall", "SOLIDIFY")
        mod.thickness, mod.offset = thickness, -1
    sub = obj.modifiers.new("Smooth", "SUBSURF")
    sub.levels = sub.render_levels = 2
    if material:
        mesh.materials.append(material)
    return smooth(obj, 60)


def text(string, location=(0, 0, 0), size=0.2, material=None, depth=0.01, bold=True, rotation=(90, 0, 0)):
    """Real 3D lettering (Chinese supported), centred; the default rotation stands it up facing -Y."""
    curve = bpy.data.curves.new("Text", "FONT")
    curve.body, curve.size, curve.extrude = string, size, depth / 2
    curve.bevel_depth = min(depth * 0.12, size * 0.01)
    curve.align_x, curve.align_y = "CENTER", "BOTTOM"
    curve.font = bpy.data.fonts.load(FONTS[bold], check_existing=True)
    obj = _link(bpy.data.objects.new("Text", curve))
    obj.location = location
    obj.rotation_euler = [math.radians(r) for r in rotation]
    curve.materials.append(material or paint((0.9, 0.9, 0.9), 0.3))
    return obj


# ---------------------------------------------------------------- animation and camera
def animate(obj, prop, keys, ease=True):
    """Keyframe "location", "scale" or "rotation" (degrees) as [(time, (x, y, z)), ...]."""
    path = {"location": "location", "scale": "scale", "rotation": "rotation_euler"}[prop]
    for t, value in keys:
        value = (value,) * 3 if not hasattr(value, "__len__") else value
        setattr(obj, path, [math.radians(v) for v in value] if prop == "rotation" else value)
        obj.keyframe_insert(path, frame=_frame(t))
    _interpolate(obj, path, ease)
    return obj


def _interpolate(obj, path, ease):
    for curve in obj.animation_data.action.fcurves:
        if curve.data_path == path:
            for point in curve.keyframe_points:
                point.interpolation = "BEZIER" if ease else "LINEAR"
                point.handle_left_type = point.handle_right_type = "AUTO_CLAMPED"


def spin(obj, degrees_per_second=30.0, duration=60.0):
    """Constant turntable rotation about Z."""
    start = tuple(math.degrees(v) for v in obj.rotation_euler)
    return animate(obj, "rotation", [(0, start), (duration, (start[0], start[1], start[2] + degrees_per_second * duration))], False)


def camera(keys, lens=50.0, fstop=2.8, focus=None):
    """Create the shot camera from [(time, location, look_at), ...]; one key makes a locked-off shot.

    focus: a point, or an object to keep sharp (default: the look_at point). Lower fstop = blurrier background.
    """
    data = bpy.data.cameras.new("Camera")
    data.lens, data.clip_start, data.clip_end = lens, 0.005, 3000
    cam = _link(bpy.data.objects.new("Camera", data))
    aim = _link(bpy.data.objects.new("Aim", None))
    track = cam.constraints.new("TRACK_TO")
    track.target, track.track_axis, track.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
    animate(cam, "location", [(t, loc) for t, loc, _ in keys])
    animate(aim, "location", [(t, at) for t, _, at in keys])
    data.dof.use_dof = True
    data.dof.aperture_fstop = fstop
    if focus is None:
        data.dof.focus_object = aim
    elif hasattr(focus, "location"):
        data.dof.focus_object = focus
    else:
        point = _link(bpy.data.objects.new("Focus", None))
        point.location = focus
        data.dof.focus_object = point
    bpy.context.scene.camera = cam
    return cam
