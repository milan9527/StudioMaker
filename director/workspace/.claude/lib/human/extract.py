# blender -b FIGURE.blend -P extract.py -- OUT.npz : all that is seen of a standing person, as points and faces in the world
import bpy, sys, numpy as np
O = sys.argv[sys.argv.index("--") + 1]; dg = bpy.context.evaluated_depsgraph_get(); D, names = {}, []
part = {}
for c in bpy.data.collections:
    if c.name == "MODEL": continue
    for o in c.objects: part.setdefault(o.name, c.name)
for o in bpy.data.objects:
    if o.hide_render or o.type not in ("MESH", "CURVES", "CURVE"): continue
    if o.type == "CURVES": P = np.empty(len(o.data.points) * 3, np.float32); o.data.attributes["position"].data.foreach_get("vector", P); V, F = P.reshape(-1, 3), np.zeros((0, 3), int); n = len(o.data.curves); co = np.repeat(np.arange(n), np.array([len(c.points) for c in o.data.curves]) if len(V) % max(n, 1) else len(V) // max(n, 1))
    elif o.type == "CURVE": continue
    else:          # the points the armature will move: without modifiers; faces as triangles
        m = o.data; V = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get("co", V); V = V.reshape(-1, 3); m.calc_loop_triangles(); F = np.empty(len(m.loop_triangles) * 3, np.int32); m.loop_triangles.foreach_get("vertices", F); F = F.reshape(-1, 3); co = None
        if not len(F): continue
    W = np.array(o.matrix_world); V = V @ W[:3, :3].T + W[:3, 3]; i = len(names); names.append(o.name); D[f"v{i}"] = V.astype(np.float32); D[f"f{i}"] = F
    if co is not None: D[f"c{i}"] = co
    print("PART", i, o.name, "|", part.get(o.name, ""), "|", o.type, len(V), V.min(0).round(2), V.max(0).round(2), [m.type for m in o.modifiers], flush=True)
np.savez(O, names=np.array(names), part=np.array([part.get(n, "") for n in names]), **D); print("EXTRACTED", len(names))
