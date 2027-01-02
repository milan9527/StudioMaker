"""The workbench: turns a scene into a model of the library, shows it, and puts library models into scenes. Runs in Blender on a GPU machine.

  gpu run A 'blender -b --factory-startup -P .claude/lib/bench.py -- pack scenes/x.blend NAME'     -> models/NAME/: model.blend (complete, for films), web.glb (light, for the
        page's 3D view), p1.jpg .. p4.jpg (path-traced from four sides), info.json (size, parts, faces). Options: --skip ground,trees  collections that do not belong to the model;
        --look noon   light of the pictures (shoot3d.LOOKS or studio); --no-pictures  only model and 3D view, for quick rounds
  gpu run A '... bench.py -- view NAME view.json out.jpg [WIDTH HEIGHT SAMPLES]'     renders the model as the user sees it on the page; view.json as sent by the page

  gpu run A '... bench.py -- stage scenes/x.blend'     -> stages/x.glb: a whole set, light, for choosing cameras on the board (20-60 s). Sky and lamps stay out.

In a scene script, after kit3d:  from bench import place;  place("pagoda", x, y, z, degrees, scale)    puts models/pagoda/model.blend there as an instance (cheap, any number of times).

A model stands on z = 0, its centre at x = y = 0, its front faces -Y, 1 unit = 1 metre. Every collection of the scene becomes a part the user can click on: name the collections in the
user's language after what one sees (CUR[0] = "屋顶"), 3 to 15 of them.
"""
import json, math, os, struct, sys, time
import bpy
import numpy as np
from mathutils import Matrix as M, Vector as V

HERE = os.path.dirname(os.path.abspath(__file__)); PROJECT = os.environ.get("PROJECT", os.getcwd())
UNIQUE, SHOWN, INSTANCES = 450_000, 2_500_000, 20_000          # triangles in the file, triangles on the screen, copies of one mesh: what a laptop's browser turns smoothly
HELPERS = {"_lib", "tmp"}


# ---------------------------------------------------------------- in scenes
def place(name, x=0, y=0, z=0, deg=0, scale=1, c=None):
    """An instance of a library model. Returns the empty that carries it."""
    key = "lib " + name
    source = bpy.data.collections.get(key)
    if not source:
        with bpy.data.libraries.load(os.path.join(PROJECT, "models", name, "model.blend")) as (there, here):
            here.collections = [n for n in there.collections if n == "MODEL"]
        source = here.collections[0]; source.name = key
    o = bpy.data.objects.new(name, None); o.instance_type = "COLLECTION"; o.instance_collection = source
    o.location = (x, y, z); o.rotation_euler = (0, 0, math.radians(deg)); o.scale = (scale,) * 3
    (c or bpy.context.scene.collection).objects.link(o)
    return o


# ---------------------------------------------------------------- the light copy for the page
def _principled(material):
    """The shader that decides what a material looks like: the first Principled behind the output, else any shader with a colour."""
    out = next((n for n in material.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    todo, seen, other = [out], set(), None
    while todo:
        n = todo.pop(0)
        if n is None or n in seen: continue
        seen.add(n)
        if n.type == "BSDF_PRINCIPLED": return n
        if other is None and n.type.startswith(("BSDF_", "EMISSION")) and "Color" in n.inputs: other = n
        todo += [l.from_node for i in n.inputs if i.type == "SHADER" for l in i.links]
    return other


def _class(material):
    """(metal, roughness, opacity, glow) of a material for the page, in steps, so that many materials share one."""
    if not material or not material.use_nodes: return (0., .6, 1., 0.)
    n = _principled(material)
    def value(name, default):
        i = n.inputs.get(name) if n else None
        if i is None: return default
        if not i.is_linked: return float(i.default_value)
        f = i.links[0].from_node          # a varied value: the middle of its ramp or range
        if f.type == "VALTORGB": return float(np.mean([e.color[0] for e in f.color_ramp.elements]))
        if f.type == "MAP_RANGE": return (f.inputs[3].default_value + f.inputs[4].default_value) / 2
        return default
    if n and n.type in ("BSDF_GLASS", "BSDF_TRANSPARENT", "BSDF_REFRACTION"): return (0., .05, .35, 0.)
    glow = (value("Strength", 1.) if n and n.type == "EMISSION" else value("Emission Strength", 0.))
    return (round(value("Metallic", 0.) * 4) / 4, round(min(1, max(.05, value("Roughness", .55))) * 5) / 5, .45 if value("Transmission Weight", 0.) > .4 else 1., 1. if glow > .2 else 0.)


def _colour_only(material):
    """Rewires a copy of the material so that it glows in its own surface colour, for baking."""
    m = material.copy(); t = m.node_tree; n = _principled(m); out = next(x for x in t.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output)
    e = t.nodes.new("ShaderNodeEmission"); i = (n.inputs.get("Base Color") or n.inputs.get("Color")) if n else None
    if n and n.type == "BSDF_PRINCIPLED" and n.inputs["Emission Strength"].default_value > .2 and max(n.inputs["Emission Color"].default_value[:3]) > 0: i = n.inputs["Emission Color"]
    if i is not None and i.is_linked: t.links.new(i.links[0].from_socket, e.inputs[0])
    else: e.inputs[0].default_value = tuple(i.default_value) if i is not None else (.5, .5, .5, 1)
    t.links.new(e.outputs[0], out.inputs[0])
    for l in list(out.inputs["Displacement"].links): t.links.remove(l)
    return m


def _thin(most=60_000, total=400_000):
    """Grass and leaves by the million are left out of the light copy: what scatters more than `most` pieces is switched off, the surface under it stays."""
    for _ in range(8):
        n = {}
        for k, i in enumerate(bpy.context.evaluated_depsgraph_get().object_instances):
            if i.is_instance and i.parent: n[i.parent.original.name] = n.get(i.parent.original.name, 0) + 1
            if k > total: break
        else: k = 0
        heavy = [x for x, c in n.items() if c > most] or ([max(n, key=n.get)] if k and n else [])
        if not heavy: return
        for x in heavy:
            o = bpy.data.objects[x]; scatter = [m for m in o.modifiers if m.type in ("NODES", "PARTICLE_SYSTEM")]
            for m in scatter: m.show_viewport = False
            if not scatter: o.hide_viewport = True
            print("LEFT OUT of the 3D view:", x, f"(more than {n[x]} pieces)", flush=True)


def _collect():
    """Everything visible, with modifiers and instances: {(mesh, part): [matrices]} and the evaluated meshes."""
    parts, groups, meshes = {}, {}, {}
    for c in bpy.data.collections:
        if c.name == "MODEL": continue
        for o in c.objects: parts.setdefault(o.name, c.name)
    dg = bpy.context.evaluated_depsgraph_get()
    for i in dg.object_instances:
        o = i.object
        if o.type not in ("MESH", "CURVE", "SURFACE", "FONT") or not i.show_self or o.original.hide_render: continue
        carrier = i.parent.original if i.is_instance and i.parent else o.original
        own = o.original.data.name + ("|" + o.original.name if o.original.modifiers else "")          # the worked-out mesh of an object with modifiers has no name of its own: left and right would be taken for one
        key = (own + "|" + "|".join(s.material.name if s.material else "" for s in o.material_slots), parts.get(carrier.name, "模型"))
        groups.setdefault(key, []).append(np.array(i.matrix_world, np.float64))
        if key[0] not in meshes:
            m = bpy.data.meshes.new_from_object(o, preserve_all_data_layers=False, depsgraph=dg)
            for k, s in enumerate(o.material_slots):          # materials may sit on the object instead of the mesh
                if k < len(m.materials) and s.material: m.materials[k] = s.material.original
            meshes[key[0]] = m
    return groups, meshes


def _glb(path, prims, nodes, materials):
    """Writes a GLB with quantised vertices and instancing. prims: mesh name -> [(material, position, normal, colour, index)]; nodes: [(mesh name, part, matrices)]"""
    blob, views, accs, meshes, index, scene = bytearray(), [], [], [], {}, []
    def add(a, kind, comp, target=None, norm=False, bounds=None):
        while len(blob) % 4: blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, **({"target": target} if target else {}), **({"byteStride": a.strides[0]} if target == 34962 else {})}); blob.extend(a.tobytes())
        accs.append({"bufferView": len(views) - 1, "componentType": comp, "count": len(a), "type": kind, **({"normalized": True} if norm else {}), **(bounds or {})}); return len(accs) - 1
    box = {}
    for name, ps in prims.items():
        lo = np.min([p[1].min(0) for p in ps], 0); hi = np.max([p[1].max(0) for p in ps], 0); half = max(float((hi - lo).max()) / 2, 1e-5); mid = (lo + hi) / 2; box[name] = (mid, half); out = []
        for mat, pos, nor, col, idx in ps:
            q = np.zeros((len(pos), 4), np.int16); q[:, :3] = np.clip(np.round((pos - mid) / half * 32767), -32767, 32767)
            n = np.zeros((len(pos), 4), np.int8); n[:, :3] = np.round(nor * 127); c = np.full((len(pos), 4), 255, np.uint8); c[:, :3] = np.clip(np.round(col * 255), 0, 255)
            out.append({"material": mat, "indices": add(idx.astype(np.uint32 if len(pos) > 65535 else np.uint16), "SCALAR", 5125 if len(pos) > 65535 else 5123, 34963), "attributes": {
                "POSITION": add(q, "VEC3", 5122, 34962, True, {"min": q[:, :3].min(0).tolist(), "max": q[:, :3].max(0).tolist()}), "NORMAL": add(n, "VEC3", 5120, 34962, True), "COLOR_0": add(c, "VEC4", 5121, 34962, True)}})
        index[name] = len(meshes); meshes.append({"primitives": out})
    Y = M(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))          # Z up -> Y up
    for name, part, ms in nodes:
        mid, half = box[name]; local = M.Translation(V(mid)) @ M.Scale(half, 4); trs = [(Y @ M(m.tolist()) @ local).decompose() for m in ms]
        node = {"mesh": index[name], "name": part, "extras": {"part": part}}
        if len(trs) == 1: t, r, s = trs[0]; node |= {"translation": list(t), "rotation": [r.x, r.y, r.z, r.w], "scale": list(s)}
        else:
            node["extensions"] = {"EXT_mesh_gpu_instancing": {"attributes": {"TRANSLATION": add(np.array([list(t) for t, _, _ in trs], np.float32), "VEC3", 5126), "ROTATION": add(np.array([[r.x, r.y, r.z, r.w] for _, r, _ in trs], np.float32), "VEC4", 5126),
                                                                             "SCALE": add(np.array([list(s) for _, _, s in trs], np.float32), "VEC3", 5126)}}}
        scene.append(node)
    mats = [{"doubleSided": True, "pbrMetallicRoughness": {"metallicFactor": me, "roughnessFactor": ro, "baseColorFactor": [1, 1, 1, al]}, **({"alphaMode": "BLEND"} if al < 1 else {}), **({"emissiveFactor": [.35, .3, .22]} if gl else {})} for me, ro, al, gl in materials]
    js = json.dumps({"asset": {"version": "2.0", "generator": "StudioMaker bench"}, "extensionsUsed": ["KHR_mesh_quantization", "EXT_mesh_gpu_instancing"], "extensionsRequired": ["KHR_mesh_quantization", "EXT_mesh_gpu_instancing"], "scene": 0, "scenes": [{"nodes": list(range(len(scene)))}],
                     "nodes": scene, "meshes": meshes, "materials": mats, "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}, ensure_ascii=False).encode()
    js += b" " * (-len(js) % 4); blob += b"\0" * (-len(blob) % 4)
    with open(path, "wb") as f: f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blob)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob)


def web(path):
    """The scene as a small GLB: details thinned out, every surface colour painted onto the vertices, repeated parts stored once."""
    _thin(); groups, meshes = _collect(); count = {}
    rng = np.random.default_rng(1)
    for k, v in groups.items():
        if len(v) > INSTANCES: groups[k] = [v[i] for i in rng.choice(len(v), INSTANCES, replace=False)]
        count[k[0]] = count.get(k[0], 0) + len(groups[k])
    tris = {}
    for n, m in list(meshes.items()):
        m.calc_loop_triangles(); tris[n] = len(m.loop_triangles)
        if not tris[n]: del meshes[n], tris[n]          # curves and points without a surface
    groups = {k: v for k, v in groups.items() if k[0] in meshes}
    keep = lambda f, g: {n: max(min(t, 60), t * min(1, f * t ** -.35 * 60, g * (t * count[n]) ** -.35 * 200)) for n, t in tris.items()}          # large meshes give more than small ones
    f = g = 1.
    while sum(keep(f, 9e9).values()) > UNIQUE: f *= .85
    while sum(t * count[n] for n, t in keep(f, g).items()) > SHOWN: g *= .85
    goal = keep(f, g)
    scene = bpy.data.scenes.new("bake"); objects, x = [], 0.; mats = {}
    for n, m in meshes.items():
        o = bpy.data.objects.new("b", m); scene.collection.objects.link(o); objects.append((n, o))
        if goal[n] < tris[n] * .97: d = o.modifiers.new("d", "DECIMATE"); d.ratio = goal[n] / tris[n]
    bpy.context.window.scene = scene; dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    for n, o in objects:
        if o.modifiers: m = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = m
        for k, a in enumerate(o.data.materials):
            if a and a.use_nodes:
                if a.name not in mats: mats[a.name] = _colour_only(a)
        # baked side by side: far enough apart that no part darkens another; each keeps the size it has in the scene
        first = next(v[0] for k, v in groups.items() if k[0] == n); size = M(first.tolist()).to_scale(); o.scale = size; w = max(o.dimensions[0] if o.dimensions[0] else 1, .1)
        lo = min((v[0] * size[0] for v in o.bound_box)); o.location = (x - lo, 0, 0); x += w + 2
    originals, data, plain = {n: list(o.data.materials) for n, o in objects}, {}, bpy.data.materials.new("_plain")
    plain.use_nodes = True; plain = _colour_only(plain)
    for number, (n, o) in enumerate(objects):
        m = o.data; m.calc_loop_triangles(); L, V_, F = len(m.loops), len(m.vertices), len(m.loop_triangles)
        def read(source, name, size, kind=np.float32): a = np.empty(size, kind); source.foreach_get(name, a); return a
        data[n] = dict(co=read(m.vertices, "co", V_ * 3).reshape(-1, 3), vi=read(m.loops, "vertex_index", L, np.int32), no=read(m.corner_normals, "vector", L * 3).reshape(-1, 3), lt=read(m.loop_triangles, "loops", F * 3, np.int32).reshape(-1, 3), mi=read(m.loop_triangles, "material_index", F, np.int32))
        if not m.materials: m.materials.append(None)
        for k, a in enumerate(originals[n] or [None]): m.materials[k] = mats.get(a.name, plain) if a else plain
        for name, values in (("_mesh", np.full(L, number, np.int32)), ("_loop", np.arange(L, dtype=np.int32))): m.attributes.new(name, "INT", "CORNER").data.foreach_set("value", values)
        o.select_set(True)
    # one mesh, one bake: Blender would prepare the whole scene again for every object
    one = objects[0][1]; bpy.context.view_layer.objects.active = one
    if len(objects) > 1: bpy.ops.object.join()
    m = one.data; m.color_attributes.active_color = m.color_attributes.new("_bake", "FLOAT_COLOR", "CORNER"); L = len(m.loops)
    sys.path.insert(0, HERE); import shoot3d; shoot3d.setup(64, 64, 8); s = scene.cycles; s.samples = 8; s.use_denoising = False; s.use_adaptive_sampling = False
    t = time.time(); bpy.ops.object.bake(type="EMIT", target="VERTEX_COLORS"); print("colours", round(time.time() - t, 1), "s", flush=True)
    owner, loop, colour = np.empty(L, np.int32), np.empty(L, np.int32), np.empty(L * 4, np.float32); m.attributes["_mesh"].data.foreach_get("value", owner); m.attributes["_loop"].data.foreach_get("value", loop); m.color_attributes["_bake"].data.foreach_get("color", colour)
    colour = np.nan_to_num(colour.reshape(-1, 4)[:, :3]); order = np.argsort(owner, kind="stable"); ends = np.searchsorted(owner[order], np.arange(len(objects) + 1)); prims, materials = {}, []
    for number, n in enumerate(data):
        d = data[n]; co, vi, no, lt, mi = (d[k] for k in ("co", "vi", "no", "lt", "mi")); cl = np.full((len(vi), 3), .5, np.float32); mine = order[ends[number]:ends[number + 1]]; cl[loop[mine]] = colour[mine]; by = {}
        for k in np.unique(mi):
            old = originals[n][k] if k < len(originals[n]) else None; c = _class(old)
            if c not in materials: materials.append(c)
            by.setdefault(materials.index(c), []).append(lt[mi == k])
        for c, faces in by.items():
            loops = np.concatenate(faces).ravel(); k = np.c_[vi[loops], np.round(no[loops] * 40), np.round(np.clip(cl[loops], 0, 1) * 24)].astype(np.int32)
            _, first, inv = np.unique(k, axis=0, return_index=True, return_inverse=True); at = loops[first]
            prims.setdefault(n, []).append((c, co[vi[at]], no[at], cl[at], inv.ravel()))
    _glb(path, prims, [(k[0], k[1], v) for k, v in groups.items() if k[0] in prims], materials)
    return {"triangles": int(sum(tris[n] * count[n] for n in tris)), "web_triangles": int(sum(len(p[4]) // 3 for v in prims.values() for p in v)), "web_mb": round(os.path.getsize(path) / 1e6, 1), "objects": int(sum(count.values()))}


# ---------------------------------------------------------------- pictures
def _corners():
    """The corners of the boxes of all parts, as an array."""
    P = [o.matrix_world @ V(c) for o in bpy.context.view_layer.objects if o.type == "MESH" and not o.hide_render for c in o.bound_box]
    for o in bpy.context.view_layer.objects:
        if o.instance_type == "COLLECTION" and o.instance_collection: P += [o.matrix_world @ q.matrix_world @ V(c) for q in o.instance_collection.all_objects if q.type == "MESH" and not q.hide_render for c in q.bound_box]
    return np.array(P)


def _bounds():
    P = _corners(); return P.min(0), P.max(0)


def _stage(look, lo, hi, w, h, samples):
    """Light and ground for pictures of a single model. Returns the camera."""
    import shoot3d; ns = {}; exec(open(os.path.join(HERE, "kit3d.py")).read(), ns); size = float(max(hi - lo))
    L = shoot3d.LOOKS.get(look)
    if L: ns["sky"](**L["sky"]); exposure = L["exp"]
    else: ns["sky"](sun_el=40, sun_az=215, strength=.7, sun=2.4, ang=12, hdri="kloofendal_48d_partly_cloudy_puresky", col=(1, .97, .93)); exposure = 0
    g = bpy.data.meshes.new("ground"); r = size * 60; z = min(0., float(lo[2])) - .002; g.from_pydata([(-r, -r, z), (r, -r, z), (r, r, z), (-r, r, z)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new("ground", g); m = bpy.data.materials.new("ground"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.34, .34, .32, 1); b.inputs["Roughness"].default_value = .8; g.materials.append(m); bpy.context.scene.collection.objects.link(o)
    cam = ns["camera"]((0, -1, 0), (0, 0, 0)); shoot3d.setup(w, h, samples, exposure); return cam


def pictures(folder, look="noon", w=1280, h=960, samples=64):
    import shoot3d
    P = _corners(); lo, hi = P.min(0), P.max(0); mid = V((lo + hi) / 2); size = hi - lo; cam = _stage(look, lo, hi, w, h, samples); cam.data.lens = 50; half = math.atan(18 / 50 * h / w)
    for n, (az, el) in enumerate(((-28, 9), (32, 24), (150, 14), (-6, 3)), 1):
        a, e = math.radians(az), math.radians(el); d = V((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))); r = float(max(size)) * .3
        v = (P - np.array(mid)) @ np.array((-d).to_track_quat("-Z", "Y").to_matrix()); t = math.tan(half) * .92          # as near as the whole model allows
        r = max(r, float((v[:, 2] + np.maximum(np.abs(v[:, 1]) / t, np.abs(v[:, 0]) / (t * w / h))).max()))
        cam.location = mid + d * r; cam.location.z = max(cam.location.z, .25 + min(0, float(lo[2]))); cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = (mid - cam.location).to_track_quat("-Z", "Y"); cam.data.clip_end = r * 80; shoot3d.still(f"{folder}/p{n}.jpg", 1)


def pack(blend, name, skip=(), look="noon", shots=True):
    folder = os.path.join(PROJECT, "models", name); os.makedirs(folder, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend)); s = bpy.context.scene; t = time.time()
    for c in list(bpy.data.collections):
        if c.name in skip: [bpy.data.objects.remove(o) for o in list(c.all_objects)]; bpy.data.collections.remove(c)
    for o in list(s.objects):
        if o.type in ("CAMERA", "LIGHT") and not (o.type == "LIGHT" and o.data.type != "SUN"): bpy.data.objects.remove(o)          # lamps belong to a model, the sun does not
    s.world = None; model = bpy.data.collections.get("MODEL") or bpy.data.collections.new("MODEL")
    if model.name not in s.collection.children: s.collection.children.link(model)
    for c in list(s.collection.children):
        if c != model and c.name not in HELPERS: s.collection.children.unlink(c); model.children.link(c)
    for o in list(s.collection.objects): s.collection.objects.unlink(o); model.objects.link(o)
    lo, hi = _bounds(); size = [round(float(x), 2) for x in hi - lo]; off = [round(float((lo[k] + hi[k]) / 2), 2) for k in (0, 1)] + [round(float(lo[2]), 2)]
    if any(abs(off[k]) > .15 * max(size) for k in (0, 1)) or abs(off[2]) > .15 * max(size): print("NOTE: the model is not centred or not on the ground; centre and lowest point:", off)
    parts = sorted({c.name for c in model.children_recursive if any(o.type == "MESH" or o.instance_collection for o in c.objects)})
    try: bpy.ops.file.pack_all()
    except RuntimeError as e: print("textures not packed:", str(e)[:200])
    bpy.ops.wm.save_as_mainfile(filepath=f"{folder}/model.blend", compress=True, copy=True)
    info = {"name": name, "size": size, "centre": off, "parts": parts, "blend_mb": round(os.path.getsize(f"{folder}/model.blend") / 1e6, 1)}; print("saved", round(time.time() - t), "s", flush=True)
    if shots: pictures(folder, look)
    bpy.ops.wm.open_mainfile(filepath=f"{folder}/model.blend"); info |= web(f"{folder}/web.glb"); json.dump(info, open(f"{folder}/info.json", "w"), ensure_ascii=False, indent=1); print("PACKED", json.dumps(info, ensure_ascii=False), round(time.time() - t), "s", flush=True)


def view(name, file, out, w=1600, h=900, samples=96):
    """view.json: {"position": [x,y,z], "target": [x,y,z], "fov": vertical degrees, "look": "noon"} in the page's coordinates (Y up)."""
    v = json.load(open(file)); z = lambda p: V((p[0], -p[2], p[1])); bpy.ops.wm.open_mainfile(filepath=os.path.join(PROJECT, "models", name, "model.blend")); lo, hi = _bounds(); import shoot3d; cam = _stage(v.get("look", "noon"), lo, hi, w, h, samples)
    cam.location = z(v["position"]); cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = (z(v["target"]) - cam.location).to_track_quat("-Z", "Y"); cam.data.sensor_fit = "VERTICAL"; cam.data.sensor_height = 24; cam.data.lens = 12 / math.tan(math.radians(v.get("fov", 40)) / 2); cam.data.clip_end = 9000; cam.data.clip_start = .01
    shoot3d.still(out, 1)


if __name__ == "__main__" and "--" in sys.argv:
    sys.path.insert(0, HERE); A = sys.argv[sys.argv.index("--") + 1:]; option = lambda k, d=None: A[A.index(k) + 1] if k in A else d
    if A[0] == "pack": pack(A[1], A[2], [x for x in (option("--skip") or "").split(",") if x], option("--look", "noon"), "--no-pictures" not in A)
    elif A[0] == "stage":
        name = os.path.basename(A[1])[:-6]; os.makedirs("stages", exist_ok=True); bpy.ops.wm.open_mainfile(filepath=os.path.abspath(A[1])); print("STAGE", f"stages/{name}.glb", json.dumps(web(f"stages/{name}.glb")), flush=True)
    elif A[0] == "view": view(A[1], A[2], A[3], *map(int, A[4:7]))
    else: raise SystemExit(__doc__)
