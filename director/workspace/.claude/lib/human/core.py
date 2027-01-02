"""core.py : the human skeleton of MHR (Meta, made from scans of real people, Apache-2.0) for any figure.
  All places in metres, x to the person's left, y to the back, z up. A person = a folder with rig.npz (made by fit.py)."""
import os, sys, math, json
import numpy as np, torch
DATA = os.environ.get("HUMAN_DATA", os.path.expanduser("~/human_data")); LOD = int(os.environ.get("HUMAN_LOD", "1")); sys.path.insert(0, DATA + "/MHR")
from mhr import MHR
torch.set_num_threads(max(2, min(8, os.cpu_count() or 4)))
M = MHR.from_files(folder=DATA + "/assets", device="cpu", lod=LOD); R_ = np.load(DATA + "/assets/rig.npz"); L_ = np.load(f"{DATA}/assets/lod{LOD}.npz"); C = M.character_torch
PN, JN, PAR = [str(x) for x in R_["parameter_names"]], [str(x) for x in R_["joint_names"]], R_["joint_parents"]; F, SI, SW = L_["faces"], L_["skin_indices"], L_["skin_weights"].astype(float)
T_ = lambda a: torch.tensor(np.asarray(a), dtype=torch.float32); AX = T_([[1., 0, 0], [0, 0, -1], [0, 1, 0]]); un = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12); S_ = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
FINGER = ("thumb", "index", "middle", "ring", "pinky"); isf = lambda n: any(t in n for t in FINGER)
# helpers of the twist go to their owner; 59 bones remain
own = {}
for i, n in enumerate(JN):
    o = n
    if n.endswith("_proc"): o = n[:2] + "wrist_twist" if "lowarm_twist3" in n or "lowarm_twist4" in n else JN[PAR[i]]
    elif n.startswith(("c_teeth", "c_tongue", "c_jaw", "c_head_null")) or "_eye" in n: o = "c_head"
    elif n.endswith("_null"): o = JN[PAR[i]]
    elif n.endswith(("talocrural", "subtalar", "transversetarsal")): o = n[:2] + "foot"
    elif n == "body_world": o = "root"
    own[n] = o
KEEP = [n for n in JN if own[n] == n]; K = {n: i for i, n in enumerate(KEEP)}; SEL = [JN.index(n) for n in KEEP]; OWN = np.array([K[own[n]] for n in JN]); NB = len(KEEP); KP = []
for n in KEEP:
    p = PAR[JN.index(n)]
    while p >= 0 and own[JN[p]] != JN[p]: p = PAR[p]
    KP.append(K[own[JN[p]]] if p >= 0 and own[JN[p]] != n else -1)
LO, HI = torch.full((204,), -9.), torch.full((204,), 9.)
for i, a, b in zip(R_["limit_parameter_index"], R_["limit_min"], R_["limit_max"]):
    if i < 204: LO[i], HI[i] = float(a), float(b)
LO[:6], HI[:6] = -1e3, 1e3
FREE = [i for i in range(136) if "flexible" not in PN[i] and "_rx" not in PN[i].replace("root_rx", "").replace("clavicle_rx", "").replace("thumb1_rx", "")]
SCALE = [i for i, n in enumerate(PN[:204]) if n in ("scale_spine_length", "scale_neck_length", "scale_shoulder_width", "scale_uparms", "scale_lowarms", "scale_hip_width", "scale_hip_height", "scale_uplegs", "scale_lowlegs", "scale_ankle_height", "scale_foot_length", "scale_r_hands", "scale_l_hands")]
def q2m(q): x, y, z, w = q.unbind(-1); return torch.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(*q.shape[:-1], 3, 3)
def body(th, ident, correct=False): v, s = M(ident, th, None, apply_correctives=correct); return (v / 100) @ AX.T, s          # skin points and joints
def bones(th): s = C.joint_parameters_to_skeleton_state(C.model_parameters_to_joint_parameters(torch.cat([th, torch.zeros(len(th), 117)], 1))); return AX @ q2m(s[:, SEL, 3:7]), (s[:, SEL, :3] / 100) @ AX.T          # axes and places
def rodrigues(w):
    w = np.asarray(w, float); a = np.linalg.norm(w, axis=-1)[..., None, None]; x, y, z = np.moveaxis(w, -1, 0); o = 0 * x; Q = np.stack([np.stack([o, -z, y], -1), np.stack([z, o, -x], -1), np.stack([-y, x, o], -1)], -2); s = np.where(a < 1e-8, 1., np.sin(a) / np.maximum(a, 1e-12)); c = np.where(a < 1e-8, .5, (1 - np.cos(a)) / np.maximum(a, 1e-12) ** 2); return np.eye(3) + s * Q + c * (Q @ Q)
def logm(R): c = np.clip((np.trace(R, axis1=-2, axis2=-1) - 1) / 2, -1, 1); a = np.arccos(c); w = np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], -1); return w * np.where(a < 1e-6, .5, a / np.maximum(2 * np.sin(a), 1e-9))[..., None]
def rz(a): c, s = np.cos(a), np.sin(a); o = 0 * c; return np.stack([np.stack([c, -s, o], -1), np.stack([s, c, o], -1), np.stack([o, o, o + 1], -1)], -2)
def slerp(A, B, t): return A @ rodrigues(logm(np.swapaxes(A, -1, -2) @ B) * np.asarray(t)[..., None])
def between(a, b): a, b = un(a), un(b); v = np.cross(a, b); c = (a * b).sum(-1); o = 0 * c; Q = np.stack([np.stack([o, -v[..., 2], v[..., 1]], -1), np.stack([v[..., 2], o, -v[..., 0]], -1), np.stack([-v[..., 1], v[..., 0], o], -1)], -2); return np.eye(3) + Q + Q @ Q / (1 + c)[..., None, None]

with torch.no_grad(): REST = {n: bones(torch.zeros(1, 204))[0][0, K[n]].numpy().astype(float) for n in KEEP}          # axes of every bone when one stands straight, arms half raised
_a, _b = un(np.array([.12, -.18, -.98])), np.array([-.86, .47, -.19]); _b = un(_b - _a * (_a @ _b)); _m = np.stack([_a, _b, np.cross(_a, _b)], -1); HANGHAND = {"l_": _m, "r_": -np.diag([-1., 1, 1]) @ _m}          # a hand that hangs at ease: palm to the thigh, thumb in front

class Person:
    """p = Person(folder); p.mats(th) -> G (frames, bones, 3x4) from the stand in which he was made, axes, places"""
    def __init__(s, folder):
        s.dir = folder; z = np.load(folder + "/rig.npz", allow_pickle=True); s.z = z; s.bind = T_(z["bind"]); s.R, s.P = T_(z["R"]), T_(z["P"]); s.lo, s.hi = torch.minimum(LO, s.bind), torch.maximum(HI, s.bind); s.p0, s.r0 = z["P"].astype(float), z["R"].astype(float)
    def fk(s, th): R, P = bones(th); return R, P
    def mats(s, th):
        with torch.no_grad(): R, P = bones(T_(th)); D = R @ s.R.transpose(1, 2)[None]; G = torch.cat([D, (P - (D @ s.P[..., None])[..., 0])[..., None]], -1).numpy(); R, P = R.numpy(), P.numpy()
        # one more: the line on which skirts hang; it goes and turns with the hips but does not lean with them
        f = D[:, K["root"], :2, 0].numpy(); a = np.arctan2(f[:, 1], f[:, 0]); Z = rz(a); h0 = (s.p0[K["l_upleg"]] + s.p0[K["r_upleg"]]) / 2; h1 = (P[:, K["l_upleg"]] + P[:, K["r_upleg"]]) / 2; return np.concatenate([G, np.concatenate([Z, (h1 - Z @ h0)[..., None]], -1)[:, None]], 1), R, P
    def skin(s, k, V, G): w, i = s.z["w_" + k], s.z["i_" + k]; Q = np.einsum("nk,nkij->nij", w, G[i]); return np.einsum("nij,nj->ni", Q[:, :, :3], V) + Q[:, :, 3]
    def solve(s, N, loss, start=None, steps=300, lr=.03, smooth=30., fingers=False, still=.3):
        """finds the movement (N frames, 204 numbers) inside the limits of a human body; loss(R, P, th) says what it should do"""
        x0 = (T_(start) if start is not None else s.bind.repeat(N, 1)).clone(); fr = torch.tensor([i for i in FREE if fingers or not isf(PN[i])]); idx = (torch.arange(N)[:, None].expand(-1, len(fr)), fr[None].expand(N, -1)); x = x0[:, fr].clone().requires_grad_(True); op = torch.optim.Adam([x], lr=lr)
        reg = T_([0. if "root" in PN[i] else .03 if any(t in PN[i] for t in ("upleg", "knee", "uparm", "elbow", "lowarm", "foot", "wrist")) else .5 if "clavicle" in PN[i] else .10 for i in fr])
        for k in range(steps):
            if k == int(steps * .68): op.param_groups[0]["lr"] = lr * .27
            th = x0.index_put(idx, x); R, P = bones(th); l = loss(R, P, th) + (reg * (x - s.bind[fr]) ** 2).sum(1).mean() * still + 20 * (torch.relu(s.lo - th) ** 2 + torch.relu(th - s.hi) ** 2).sum(1).mean()
            if N > 2: l = l + ((x[2:] - 2 * x[1:-1] + x[:-2]) ** 2).sum(1).mean() * smooth
            op.zero_grad(); l.backward(); op.step()
        return th.detach().numpy(), float(l)
    def shoulders(s, R, P, up, fwd):
        """keeps the shoulders down: seen from the breast they rise by up (m) and go forward by fwd, no more"""
        o = 0
        for q in ("l_", "r_"): r = s.r0[K["c_spine3"]].T @ (s.p0[K[q + "uparm"]] - s.p0[K["c_spine3"]]); w = np.stack([0 * up, -fwd, up], 1) @ s.r0[K["c_spine3"]]; o = o + ((torch.einsum("nij,ni->nj", R[:, K["c_spine3"]], P[:, K[q + "uparm"]] - P[:, K["c_spine3"]]) - T_(r + w)) ** 2).sum(1).mean()
        return o
