# blender -b FIGURE.blend -P apply.py -- PERSON_DIR OUT.blend [NAME=clip.npz ...] : gives the figure its skeleton (armature "骨骼"), hangs everything on it and keeps the movements as actions
import bpy, sys, os, json, numpy as np; from mathutils import Matrix, Vector
D, OUT, *CL = sys.argv[sys.argv.index("--") + 1:]; Z = np.load(D + "/rig.npz", allow_pickle=True); KEEP = [str(x) for x in Z["keep"]]; names = [str(x) for x in Z["names"]]; kinds = [str(x) for x in Z["kinds"]]; P, R, T, par = Z["P"].astype(float), Z["R"].astype(float), Z["tip"].astype(float), Z["par"]
side = lambda n: n[2:] + (".L" if n[:2] == "l_" else ".R" if n[:2] == "r_" else ""); BN = ["root" if n == "root" else side(n) for n in KEEP] + ["skirt_hang"]; sc = bpy.context.scene
c = bpy.data.collections.get("骨架") or bpy.data.collections.new("骨架"); [sc.collection.children.link(c) for _ in [0] if c.name not in sc.collection.children]
old = bpy.data.objects.get("骨骼"); old and bpy.data.objects.remove(old); ar = bpy.data.armatures.new("骨骼"); rig = bpy.data.objects.new("骨骼", ar); c.objects.link(rig); bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode="EDIT")
for i, n in enumerate(BN[:-1]):          # along the bone = its Y; the hinge of fingers, elbows and knees = its Z, plus is bending
    e = ar.edit_bones.new(n); x = R[i][:, 0]; e.head = P[i]; d = x * (1 if (T[i] - P[i]) @ x >= 0 else -1); e.tail = P[i] + d * max(np.linalg.norm(T[i] - P[i]), .018); e.align_roll(Vector(R[i][:, 2]))
    if par[i] >= 0: e.parent = ar.edit_bones[BN[par[i]]]
h = (P[KEEP.index("l_upleg")] + P[KEEP.index("r_upleg")]) / 2; e = ar.edit_bones.new("skirt_hang"); e.head = h; e.tail = h - [0, 0, .25]; bpy.ops.object.mode_set(mode="OBJECT"); rig.show_in_front = True; ar.display_type = "STICK"; [setattr(p, "rotation_mode", "XYZ") for p in rig.pose.bones]
q = rig.pose.bones["skirt_hang"]; k = q.constraints.new("COPY_LOCATION"); k.target, k.subtarget = rig, "root"; k.use_offset = True; k.target_space = k.owner_space = "LOCAL_WITH_PARENT"; k.influence = 0.          # for posing by hand set this to 1; the kept movements move it themselves
def groups(o, w, i):
    g = np.round(w * 60).astype(int)
    for b in np.unique(i):
        x = np.where(i == b, g, 0).max(1)
        if x.any(): v = o.vertex_groups.get(BN[b]) or o.vertex_groups.new(name=BN[b]); [v.add(np.flatnonzero(x == a).tolist(), a / 60, "REPLACE") for a in np.unique(x[x > 0])]
held = {}
def empty(b):          # stands still in the stand, moves as the bone moves
    if b not in held: e = bpy.data.objects.new("随" + b, None); e.empty_display_size = .02; c.objects.link(e); e.parent = rig; e.parent_type = "BONE"; e.parent_bone = b; bpy.context.view_layer.update(); e.matrix_world = Matrix.Identity(4); held[b] = e
    return held[b]
def hair(o, w, i):          # hair of the new kind knows no armature: its points are moved by the two or three bones that matter
    W = np.array(o.matrix_world); a = np.empty(len(o.data.points) * 3, np.float32); A = o.data.attributes["position"].data; A.foreach_get("vector", a); a = a.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]; o.parent = None; o.matrix_world = Matrix.Identity(4); A.foreach_set("vector", a.astype(np.float32).ravel()); t = np.zeros(len(BN)); np.add.at(t, i.ravel(), w.ravel()); top = [b for b in np.argsort(-t)[:3] if t[b] > .002 * t.sum()]; full = np.stack([np.where(i == b, w, 0).sum(1) for b in top], 1); full /= np.maximum(full.sum(1, keepdims=True), 1e-9); g = bpy.data.node_groups.new("hang " + o.name, "GeometryNodeTree"); g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry"); nd, ln = g.nodes, g.links; I, O_, pos = nd.new("NodeGroupInput"), nd.new("NodeGroupOutput"), nd.new("GeometryNodeInputPosition"); s = None
    for j, b in enumerate(top):
        at = o.data.attributes.new(f"hang{j}", "FLOAT", "POINT"); at.data.foreach_set("value", full[:, j].astype(np.float32)); ob = nd.new("GeometryNodeObjectInfo"); ob.inputs["Object"].default_value = empty(BN[b]); tp = nd.new("FunctionNodeTransformPoint"); ln.new(pos.outputs[0], tp.inputs[0]); ln.new(ob.outputs["Transform"], tp.inputs[1]); na = nd.new("GeometryNodeInputNamedAttribute"); na.data_type = "FLOAT"; na.inputs["Name"].default_value = f"hang{j}"; m = nd.new("ShaderNodeVectorMath"); m.operation = "SCALE"; ln.new(tp.outputs[0], m.inputs[0]); ln.new(na.outputs["Attribute"], m.inputs["Scale"])
        if s is None: s = m.outputs[0]
        else: ad = nd.new("ShaderNodeVectorMath"); ln.new(s, ad.inputs[0]); ln.new(m.outputs[0], ad.inputs[1]); s = ad.outputs[0]
    sp = nd.new("GeometryNodeSetPosition"); ln.new(I.outputs[0], sp.inputs["Geometry"]); ln.new(s, sp.inputs["Position"]); ln.new(sp.outputs[0], O_.inputs[0]); o.modifiers.new("骨骼", "NODES").node_group = g
n_ = 0
for i, n in enumerate(names):
    o = bpy.data.objects.get(n)
    if not o: print("gone", n); continue
    w, ii = Z[f"w_{i}"], Z[f"i_{i}"]
    if o.type == "CURVES": hair(o, w, ii); continue
    if o.data.users > 1: o.data = o.data.copy()
    assert len(o.data.vertices) == len(w), n; W = o.matrix_world.copy(); o.parent = None; o.matrix_world = W; [o.vertex_groups.remove(v) for v in list(o.vertex_groups) if v.name in BN]; groups(o, w, ii); m = o.modifiers.new("骨骼", "ARMATURE"); m.object = rig; o.modifiers.move(len(o.modifiers) - 1, 0); n_ += 1
    if f"hide_{i}" in Z.files: v = o.vertex_groups.new(name="衣内不显示"); v.add(Z[f"hide_{i}"].tolist(), 1., "REPLACE"); m = o.modifiers.new("衣内不显示", "MASK"); m.vertex_group = v.name; m.invert_vertex_group = True; o.modifiers.move(len(o.modifiers) - 1, 1)
print("HUNG", n_, "things and", len(held), "helpers of the hair", flush=True)
def action(name, G):
    G = G[:, :, :, :].astype(float); rest = [np.array(ar.bones[n].matrix_local) for n in BN]; pa = list(par) + [-1]; N = len(G); old = bpy.data.actions.get(name); old and bpy.data.actions.remove(old); act = bpy.data.actions.new(name); act.use_fake_user = True; rig.animation_data_create(); rig.animation_data.action = act; E, L = np.zeros((N, len(BN), 3)), np.zeros((N, len(BN), 3)); last = [None] * len(BN)
    for f in range(N):
        W = [np.r_[G[f, i], [[0, 0, 0, 1.]]] @ rest[i] for i in range(len(BN))]
        for i in range(len(BN)): p = pa[i]; l = np.linalg.inv(rest[i]) @ W[i] if p < 0 else np.linalg.inv(np.linalg.inv(rest[p]) @ rest[i]) @ (np.linalg.inv(W[p]) @ W[i]); m = Matrix(l.tolist()); e = m.to_euler("XYZ", last[i]) if last[i] else m.to_euler("XYZ"); last[i] = e; E[f, i] = e[:]; L[f, i] = m.translation[:]
    t = np.arange(1, N + 1, dtype=float)
    def cv(path, k, v): c_ = act.fcurves.new(path, index=k); c_.keyframe_points.add(N); c_.keyframe_points.foreach_set("co", np.c_[t, v].ravel()); c_.update()
    for i, n in enumerate(BN): [cv(f'pose.bones["{n}"].rotation_euler', k, E[:, i, k]) for k in range(3)]; (np.abs(L[:, i]).max() > 1e-4) and [cv(f'pose.bones["{n}"].location', k, L[:, i, k]) for k in range(3)]
    print("ACTION", name, N, flush=True)
for a in CL: n, f = a.split("=", 1); action(n, np.load(f)["G"])
rig.animation_data_create(); rig.animation_data.action = None; [setattr(p, "matrix_basis", Matrix.Identity(4)) for p in rig.pose.bones]; bpy.context.view_layer.update(); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT), compress=True); print("SAVED", OUT, round(os.path.getsize(OUT) / 1e6, 1), "MB")
