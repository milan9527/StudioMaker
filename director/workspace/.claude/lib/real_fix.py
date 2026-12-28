"""Shading of refined people (refine.py), used by real_stage.py after they are built: pose = real_fix.apply(WHO, s, cam); pose(i) after each pose of the people.

They keep the drawing of their lids, face and head share one soft shading where they meet, light passes the half faded layer between them, a lining closes the collar. People without refined.json (the shared library, tuned by hand) stay as they are."""
import json, os
import bpy
import numpy as np
from mathutils.kdtree import KDTree
S = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
def tree(P): k = KDTree(len(P)); [k.insert(p, i) for i, p in enumerate(P)]; k.balance(); return k
def values(o, name): a = o.data.attributes[name].data; x = np.empty(len(a), np.float32); a.foreach_get("value", x); return x
def put(o, name, x): o.data.attributes[name].data.foreach_set("value", x.astype(np.float32))
def first(o): return o.data.materials[0].node_tree


def light(g):
    for n in first(g["face"]).nodes:
        if n.type == "HUE_SAT" and abs(n.inputs["Value"].default_value - 1.30) < .01: n.inputs["Value"].default_value = .97; n.inputs["Saturation"].default_value = .92          # the skin round the eyes was bleached
    r = g["RIM"][0].data; r.color = (.92, .90, .88); r.energy *= .62          # a cold light from behind paints black hair blue
    for n in ("body", "face"):          # one translucency
        i = first(g[n]).nodes["Principled BSDF"].inputs["Subsurface Weight"]
        if i.links: m = i.links[0].from_node; m.inputs["To Min"].default_value = m.inputs["To Max"].default_value = .10
    for n in ("face", "body", "neck"):          # only the camera sees the half faded layer, light of every kind passes; sampled light was stopped there and left a dark trace
        t = first(g[n])
        for l in [x for x in t.nodes if x.type == "LIGHT_PATH"]:
            to = [x.to_socket for x in l.outputs["Is Shadow Ray"].links]
            if to:
                q = t.nodes.new("ShaderNodeMath"); q.operation = "SUBTRACT"; q.inputs[0].default_value = 1; t.links.new(l.outputs["Is Camera Ray"], q.inputs[1])
                for x in to: t.links.new(q.outputs[0], x)


def seam(g):
    """Forehead, temples, cheeks: face and head share one soft shading, as they do under the jaw."""
    vp, fp, Nb, Nf, cx, ez, of, fade = g["vp_"], g["fp_"], g["Nb"], g["Nf"], g["CX"], g["EZ"], g["OFF"], values(g["face"], "fade")
    mouth = (np.abs(fp[:, 0] - cx - of[0]) < .036) & (fp[:, 2] - of[2] < ez + .012); rim = tree(fp[(fade > .05) & (fade < .95) & g["skf"] & ~mouth])
    def zone(P, ok):
        d = np.full(len(P), 9.); I = np.flatnonzero(ok); d[I] = [rim.find(p)[2] for p in P[I]]; x, z = np.abs(P[:, 0] - cx - of[0]), P[:, 2] - of[2] - ez; brow = S((.052 - x) / .006) * S((z - .004) / .004) * S((.037 - z) / .005); eye = S((.041 - x) / .005) * S((.016 - np.abs(z)) / .004)
        r = np.where(z > .036, .030, .015); return S((r - d) / (r * .7)) * ok * (1 - np.maximum(brow, eye)) * S((z + .085) / .02)
    W = [zone(vp, (g["hmask"] < .06) & g["uf_"]), zone(fp, g["skf"])]; kf, over = tree(fp), np.zeros(len(vp), bool)
    for a in np.flatnonzero(W[0] > 0): h = kf.find(vp[a]); over[a] = fade[h[1]] > .5 and h[2] < .012
    see, front = (W[0] > 0) & ~over, (W[1] > 0) & (fade > .5); P, N = np.concatenate([vp[see], fp[front]]), np.concatenate([Nb[see], Nf[front]]); out = ((P - [cx + of[0], fp[:, 1].min() + .085, ez + of[2]]) * N).sum(1) > 0; P, N = P[out], N[out]; j = max(1, len(P) // 9000); P, N = P[::j], N[::j]; near = tree(P)
    for n, (o, V, w) in enumerate(((g["body"], vp, W[0]), (g["face"], fp, W[1]))):
        I, q = g["SN"][n]; old = values(o, "calmz"); Q = np.zeros((len(V), 3)); Q[I] = q * old[I][:, None]
        for a in np.flatnonzero(w > 0): r = .032 if V[a][2] - of[2] - ez > .036 else .018; h = near.find_range(V[a], r) or near.find_n(V[a], 8); v = (N[[x[1] for x in h]] * np.exp(-(np.array([x[2] for x in h]) / (r * .6)) ** 2)[:, None]).sum(0); Q[a] += v / (np.linalg.norm(v) + 1e-9) * w[a]
        new = np.maximum(old, w); I = np.flatnonzero(new > 0); Q = Q[I]; g["SN"][n] = (I, Q / (np.linalg.norm(Q, axis=1, keepdims=True) + 1e-9)); put(o, "calmz", new)


def nape(g):
    """Behind the ear the soft shading came from surfaces inside the neck and turned the skin black: there each skin keeps its own."""
    for n, (o, P, N) in ((0, (g["body"], g["vp_"], g["Nb"])), (2, (g["neck"], g["NV"], g["Nn"]))): I, q = g["SN"][n]; dot = np.ones(len(P)); dot[I] = (q * N[I]).sum(1); back = S((P[:, 1] - (g["ctr"][1] - .034)) / .012) * (P[:, 2] - g["OFF"][2] < g["EZ"] - .02); put(o, "calmz", values(o, "calmz") * (1 - back * (1 - S((dot - .2) / .5))))


def lining(g, s, f):
    z = np.load(f); V = z["v"] * g["UF"]; me = bpy.data.meshes.new("lining"); me.from_pydata([tuple(x) for x in V], [], z["f"].tolist()); me.shade_smooth(); o = bpy.data.objects.new("lining", me); s.collection.objects.link(o)
    m = bpy.data.materials.new("lining"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*(np.clip(z["colour"], 0, 1) ** 2.2), 1); b.inputs["Roughness"].default_value = .8; me.materials.append(m); [g[c].objects.link(o) for c in ("mine", "back_", "yes", "own")]; return o, V


def apply(WHO, s, cam):
    todo = []
    for id, g in WHO.items():
        d = g["D"]
        if not os.path.exists(d + "/refined.json"): continue
        light(g); seam(g); nape(g); todo += [(g, *lining(g, s, d + "/lining.npz"))] if os.path.exists(d + "/lining.npz") else []; print("refined", id, flush=True)
    def pose(i):
        for g, o, V in todo: o.data.vertices.foreach_set("co", g["joint"]("torso", min(i, g["n"] - 1), V).astype(np.float32).ravel()); o.data.update()
    return pose
