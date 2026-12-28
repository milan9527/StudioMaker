# The under-dress goes on behind the lapels of the innkeeper: closes the holes the modeller left between the layers of her collar.
import numpy as np
LIN = []
for id_, g in WHO.items():
    if id_ != "suniang": continue
    Z_ = np.load(os.environ["PROJECT"] + "/work/lining.npz"); V, F = Z_["v"] * g["UF"], Z_["f"].tolist(); me = bpy.data.meshes.new("lining"); me.from_pydata([tuple(x) for x in V], [], F); me.shade_smooth(); o = bpy.data.objects.new("lining", me); s.collection.objects.link(o)
    m = bpy.data.materials.new("lining"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.62, .56, .42, 1); b.inputs["Roughness"].default_value = .8; me.materials.append(m)
    for c in ("mine", "back_", "yes", "own"): g[c].objects.link(o)
    LIN.append((g, o, V)); print("lining", len(F), "faces")
NEAR = {k: dict(np.load(os.environ["PROJECT"] + f"/work/near_{k}.npz")) for k in WHO if k == "xingke"}; FAR = {}
def column(id_, i, near):
    """The neck that goes on inside the head closes a gap behind his jaw in wide shots; near, where it would show at the jaw, the neck as modelled."""
    g = WHO[id_]; me = g["neck"].data; a = me.attributes["show"]
    if id_ not in FAR: x = np.empty(len(a.data), np.float32); a.data.foreach_get("value", x); FAR[id_] = x
    a.data.foreach_set("value", (NEAR[id_]["na"] if near else FAR[id_]).astype(np.float32))
    if near: V = NEAR[id_]["nv"].astype(np.float64) * g["UF"]; j = min(i, g["n"] - 1); me.vertices.foreach_set("co", (g["joint"]("torso", j, V) * (1 - g["NH"]) + g["joint"]("head", j, V) * g["NH"]).astype(np.float32).ravel())
    me.update()
def after_pose(i):
    if "xingke" in NEAR: column("xingke", i, cam.data.lens > 60)
    for g, o, V in LIN: o.data.vertices.foreach_set("co", g["joint"]("torso", min(i, g["n"] - 1), V).astype(np.float32).ravel()); o.data.update()
if os.environ.get("DBGX"):
    def _em(c, mode):
        m = bpy.data.materials.new("dbg"); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]
        if mode == "id": b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Emission Color"].default_value = (*c, 1); b.inputs["Emission Strength"].default_value = .8
        else: b.inputs["Base Color"].default_value = (*[.35 + .3 * x for x in c], 1); b.inputs["Roughness"].default_value = .7
        return m
    for id_, g in WHO.items():
        for n_, c in (("body", (1, 0, 0)), ("face", (0, 1, 0)), ("neck", (0, 0, 1)), ("low", (1, 1, 0)), ("ho", (.0, .6, 1))):
            o = g[n_]
            for k in range(len(o.data.materials) or 1): o.data.materials[k] = _em(c, os.environ["DBGX"])
    for _, o, _v in LIN: o.data.materials[0] = _em((1, 0, 1), os.environ["DBGX"])
if os.environ.get("DBGP"):
    from bpy_extras.object_utils import world_to_camera_view as w2c
    def dbgp(i):
        try: dbgp_(i)
        except Exception:
            import traceback; open(os.environ['PROJECT']+'/work/dbgp.txt','a').write(traceback.format_exc())
    def dbgp_(i):
        sc = s; cam = sc.camera; X, Y, R_ = [float(q) for q in os.environ["DBGP"].split(",")]
        for id_, g in WHO.items():
            for n_ in ("body", "neck", "low"):
                me = g[n_].data; M = g[n_].matrix_world; near = []
                for k, v in enumerate(me.vertices):
                    p = w2c(sc, cam, M @ v.co)
                    if abs(p.x * 1920 - X) < R_ and abs((1 - p.y) * 1080 - Y) < R_: near.append((round(p.z, 3), k))
                near.sort(); at_ = me.attributes.get("show"); print("DBGP", id_, n_, len(near), [(z, k, round(at_.data[k].value, 2) if at_ else None) for z, k in near[:12]], [tuple(round(q,3) for q in (WHO[id_]["NV"][near[0][1]] if n_=="neck" and near and "NV" in g else (0,))) ], flush=True, file=open(os.environ["PROJECT"]+"/work/dbgp.txt","a"))

# NEUTRAL: the skin round the eyes keeps the drawing of the lids (the library bleaches it), and the cold light from behind no longer paints the hair blue
for id_, g in WHO.items():
    for nd_ in g["face"].data.materials[0].node_tree.nodes:
        if nd_.type == "HUE_SAT" and abs(nd_.inputs["Value"].default_value - 1.30) < .01: nd_.inputs["Value"].default_value = float(os.environ.get("LIDV", .97)); nd_.inputs["Saturation"].default_value = float(os.environ.get("LIDS", .92))
    r_ = g["RIM"][0].data; r_.color = (.92, .90, .88); r_.energy *= .62

# RIMSOFT: where face and head meet at forehead, temples and cheeks both share one soft shading, as the library does under the jaw
from mathutils.kdtree import KDTree as _KD
_S = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
for id_, g in WHO.items():
    vp, fp, Nb, Nf, CX_, EZ_, OF = g["vp_"], g["fp_"], g["Nb"], g["Nf"], g["CX"], g["EZ"], g["OFF"]; fa = np.empty(len(fp), np.float32); g["face"].data.attributes["fade"].data.foreach_get("value", fa)
    mo = (np.abs(fp[:, 0] - CX_ - OF[0]) < .036) & (fp[:, 2] - OF[2] < EZ_ + .012); rim = fp[(fa > .05) & (fa < .95) & g["skf"] & ~mo]; kr = _KD(len(rim)); [kr.insert(p, i) for i, p in enumerate(rim)]; kr.balance(); dist = lambda P: np.array([kr.find(p)[2] for p in P])
    def zone2(P, ok):
        d = np.where(ok, 0, 9.); I = np.flatnonzero(ok); d[I] = dist(P[I]); x = np.abs(P[:, 0] - CX_ - OF[0]); z = P[:, 2] - OF[2] - EZ_; brow = _S((.052 - x) / .006) * _S((z - .004) / .004) * _S((.037 - z) / .005); eye = _S((.041 - x) / .005) * _S((.016 - np.abs(z)) / .004); R = np.where(z > .036, .030, .015); return _S((R - d) / (R * .7)) * ok * (1 - np.maximum(brow, eye)) * _S((z + .085) / .02)
    kf = _KD(len(fp)); [kf.insert(p, i) for i, p in enumerate(fp)]; kf.balance(); over = np.zeros(len(vp), bool)
    W2 = [zone2(vp, (g["hmask"] < .06) & g["uf_"]), zone2(fp, g["skf"])]
    for a in np.flatnonzero(W2[0] > 0): h_ = kf.find(vp[a]); over[a] = fa[h_[1]] > .5 and h_[2] < .012
    see = (W2[0] > 0) & ~over; PT2 = np.concatenate([vp[see], fp[(W2[1] > 0) & (fa > .5)]]); NT2 = np.concatenate([Nb[see], Nf[(W2[1] > 0) & (fa > .5)]]); c2 = np.array([CX_ + OF[0], fp[:, 1].min() + .085, EZ_ + OF[2]]); oo = ((PT2 - c2) * NT2).sum(1) > 0; PT2, NT2 = PT2[oo], NT2[oo]
    st_ = max(1, len(PT2) // 9000); PT2, NT2 = PT2[::st_], NT2[::st_]; k2 = _KD(len(PT2)); [k2.insert(p, i) for i, p in enumerate(PT2)]; k2.balance()
    for n_, (o, P, W) in enumerate(((g["body"], vp, W2[0]), (g["face"], fp, W2[1]))):
        I0, q0 = g["SN"][n_]; Wo = np.empty(len(P), np.float32); o.data.attributes["calmz"].data.foreach_get("value", Wo); Q = np.zeros((len(P), 3)); Q[I0] = q0 * Wo[I0][:, None]; J = np.flatnonzero(W > 0)
        for a in J:
            z_ = P[a][2] - OF[2] - EZ_; r_ = .032 if z_ > .036 else .018; h = k2.find_range(P[a], r_) or k2.find_n(P[a], 8); dd = np.array([x[2] for x in h]); v_ = (NT2[[x[1] for x in h]] * np.exp(-(dd / (r_ * .6)) ** 2)[:, None]).sum(0); Q[a] += v_ / (np.linalg.norm(v_) + 1e-9) * W[a]
        Wn = np.maximum(Wo, W); I1 = np.flatnonzero(Wn > 0); Q = Q[I1]; Q /= np.linalg.norm(Q, axis=1, keepdims=True) + 1e-9; g["SN"][n_] = (I1, Q); o.data.attributes["calmz"].data.foreach_set("value", Wn.astype(np.float32)); print("rim soft", id_, n_, len(J), flush=True)
# one translucency for face, head and neck, so that no band shows where they meet
for id_, g in WHO.items():
    for n_ in ("body", "face"):
        for m_ in g[n_].data.materials[:1]:
            i_ = m_.node_tree.nodes["Principled BSDF"].inputs["Subsurface Weight"]
            if i_.links: nd_ = i_.links[0].from_node; nd_.inputs["To Min"].default_value = .10; nd_.inputs["To Max"].default_value = float(os.environ.get("SSM", .10))
if os.environ.get("HARD"):
    for g in WHO.values(): a_ = g["face"].data.attributes["fade"]; x_ = np.empty(len(a_.data), np.float32); a_.data.foreach_get("value", x_); a_.data.foreach_set("value", (x_ > .5).astype(np.float32))
if os.environ.get("DBGH"):
    for g in WHO.values():
        a_ = g["face"].data.attributes["fade"]; x_ = np.empty(len(a_.data), np.float32); a_.data.foreach_get("value", x_)
        if os.environ["DBGH"] == "face": a_.data.foreach_set("value", np.where(x_ > .02, 1, 0).astype(np.float32))
        else: a_.data.foreach_set("value", np.zeros(len(x_), np.float32))
# in the overlap of face and head only the camera sees the half faded layer; light in any form passes (sampled light was stopped there and left a dark trace)
if not os.environ.get("OLDPATH"):
    for g in WHO.values():
        for n_ in ("face", "body", "neck"):
            t_ = g[n_].data.materials[0].node_tree
            for nd_ in [x for x in t_.nodes if x.type == "LIGHT_PATH"]:
                to = [l.to_socket for l in nd_.outputs["Is Shadow Ray"].links]
                if not to: continue
                q_ = t_.nodes.new("ShaderNodeMath"); q_.operation = "SUBTRACT"; q_.inputs[0].default_value = 1; t_.links.new(nd_.outputs["Is Camera Ray"], q_.inputs[1])
                for x in to: t_.links.new(q_.outputs[0], x)
# behind the ear the soft shading was taken from surfaces inside the neck and turned the skin black: there each skin keeps its own shading
if not os.environ.get("OLDNAPE"):
    for id_, g in WHO.items():
        for n_, (o, P, Nx) in enumerate(((g["body"], g["vp_"], g["Nb"]), (g["face"], None, None), (g["neck"], g["NV"], g["Nn"]))):
            if P is None: continue
            I0, q0 = g["SN"][n_]; W_ = np.empty(len(P), np.float32); o.data.attributes["calmz"].data.foreach_get("value", W_); dot = np.ones(len(P)); dot[I0] = (q0 * Nx[I0]).sum(1)
            back = _S((P[:, 1] - (g["ctr"][1] - .034)) / .012) * (P[:, 2] - g["OFF"][2] < g["EZ"] - .02); bad = back * (1 - _S((dot - .2) / .5)); print("nape", id_, n_, (bad > .5).sum(), flush=True, file=open(os.environ["PROJECT"] + "/work/nape.txt", "a")); o.data.attributes["calmz"].data.foreach_set("value", (W_ * (1 - bad)).astype(np.float32))
