"""fit.py FIGURE.npz PERSON_DIR [marks.json] : lays the human body of MHR into a standing, dressed figure (extract.py) and keeps its skeleton -> PERSON_DIR/fit.npz, marks.json, fit.jpg
  The joints are found in pictures of the figure (MediaPipe); marks.json {"l_wrist": [x, y, z], ...} overrules them: look at fit.jpg and correct what sits wrong."""
from core import *; from ras import raster; from PIL import Image, ImageDraw; from scipy.spatial import cKDTree; import time
T0 = time.time(); X, OUT = sys.argv[1:3]; os.makedirs(OUT, exist_ok=True); z = np.load(X); names = [str(n) for n in z["names"]]
Vs, Fs, n = [], [], 0
for i in range(len(names)):
    f = z[f"f{i}"]
    if len(f): Vs.append(z[f"v{i}"].astype(float)); Fs.append(f.astype(np.int64) + n); n += len(Vs[-1])
V, F0 = np.concatenate(Vs), np.concatenate(Fs); cen = V[:, :2].min(0) / 2 + V[:, :2].max(0) / 2; H = V[:, 2].max(); print("figure", len(V), "points, tall", round(H, 2))
def shot(a, e=0., px=900):
    """depth picture from direction a (degrees round the figure, 0 = from the front): points, normals, clay picture"""
    a, e = math.radians(a), math.radians(e); d = np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)]); r = np.array([math.cos(a), math.sin(a), 0]); u = np.cross(d, r) * -1; u = np.cross(r, -d) if (np.cross(r, -d))[2] < 0 else np.cross(r, -d); u = u * np.sign(u[2] + 1e-9); k = px * .92 / max(H, 1.2); c = np.array([cen[0], cen[1], H / 2]); q = V - c; D, T, B = raster(np.c_[q @ r * k + px / 2, px / 2 - q @ u * k, -(q @ d)], F0, px, px); m = T >= 0; t = F0[T[m]]; P = (V[t] * B[m][..., None]).sum(1); N = np.cross(V[t[:, 1]] - V[t[:, 0]], V[t[:, 2]] - V[t[:, 0]]); N = un(N); N *= np.sign((N @ d))[:, None] + (N @ d == 0)[:, None]; im = np.full((px, px, 3), .93); l = np.clip(N @ un(d + r * .6 + u * .7), 0, 1); im[m] = (np.array([.80, .66, .58]) * (.30 + .80 * l)[:, None]); return dict(P=P, N=N, d=d, im=(np.clip(im, 0, 1) ** .7 * 255).astype(np.uint8), k=k, c=c, r=r, u=u, m=m, px=px)
views = [shot(a, e) for a, e in [(x, 0) for x in range(0, 360, 30)] + [(x, 40) for x in range(0, 360, 60)]]
SP = np.concatenate([v["P"][::9] for v in views]); SN = np.concatenate([v["N"][::9] for v in views]); print("seen surface", len(SP), round(time.time() - T0), "s")
# ---- joints in the pictures
import mediapipe as mp; from mediapipe.tasks import python as mt; from mediapipe.tasks.python import vision as mv
det = mv.PoseLandmarker.create_from_options(mv.PoseLandmarkerOptions(base_options=mt.BaseOptions(model_asset_path=DATA + "/pose.task"), num_poses=1, min_pose_detection_confidence=.3))
def pose(v): r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(v["im"]))); return None if not r.pose_landmarks else np.array([[p.x * v["px"], p.y * v["px"], p.visibility] for p in r.pose_landmarks[0]])
NM = dict(nose=0, l_eye=2, r_eye=5, l_ear=7, r_ear=8, l_uparm=11, r_uparm=12, l_lowarm=13, r_lowarm=14, l_wrist=15, r_wrist=16, l_index=19, r_index=20, l_upleg=23, r_upleg=24, l_lowleg=25, r_lowleg=26, l_foot=27, r_foot=28, l_ball=31, r_ball=32)
rays = {k: [] for k in NM}; shots = []
for a in (0, -20, 20, -45, 45, 90, -90):
    v = shot(a); L = pose(v); shots.append((a, v, L))
    if L is None: print("nobody found from", a); continue
    for k, i in NM.items():
        if a in (90, -90) and k not in ("nose", "l_foot", "r_foot", "l_ball", "r_ball", "l_lowleg", "r_lowleg"): continue          # from the side left and right are easily taken for each other
        p = v["c"] + v["r"] * (L[i, 0] - v["px"] / 2) / v["k"] + v["u"] * (v["px"] / 2 - L[i, 1]) / v["k"]; rays[k].append((p, v["d"], L[i, 2] * (1. if abs(a) < 30 else .7)))
marks = {}
for k, R in rays.items():
    if len(R) < 2: continue
    w = np.ones(len(R)); P, D, W = np.array([r[0] for r in R]), np.array([r[1] for r in R]), np.array([r[2] for r in R]) + .02
    for _ in range(12): A = sum(wi * Wi * (np.eye(3) - np.outer(d, d)) for wi, Wi, d in zip(w, W, D)); b = sum(wi * Wi * (np.eye(3) - np.outer(d, d)) @ p for wi, Wi, d, p in zip(w, W, D, P)); x = np.linalg.solve(A, b); e = np.linalg.norm(np.cross(P - x, D), axis=1); w = 1 / (1 + (e / .02) ** 2)
    marks[k] = dict(at=x, off=float((e * w).sum() / w.sum()))
for q in ("l_", "r_"):          # the picture shows the tip of the foot; the bone ends at the ball
    if q + "ball" in marks and q + "foot" in marks: a, b = marks[q + "foot"]["at"], marks[q + "ball"]["at"]; b = a + (b - a) * .68; b[2] = .035; marks[q + "ball"]["at"] = b
if len(sys.argv) > 3: [marks.__setitem__(k, dict(at=np.array(v, float), off=0., own=True)) for k, v in json.load(open(sys.argv[3])).items()]
print("marks", {k: (v["at"].round(2).tolist(), round(v["off"] * 1000)) for k, v in marks.items()}, flush=True)
# ---- the body
th = torch.zeros(204, requires_grad=True); idt = torch.zeros(45, requires_grad=True); par = [i for i in range(136) if "flexible" not in PN[i]]; fr = torch.tensor(par + SCALE); x = torch.zeros(len(fr), requires_grad=True)
B0, _ = body(torch.zeros(1, 204), torch.zeros(1, 45)); B0 = B0[0].numpy(); EYE = {s: JN.index(s + "eye") for s in ("l_", "r_")}; cand = {"nose": int(np.argmin(B0[:, 1] + 9 * (np.abs(B0[:, 0]) > .012) + 9 * (B0[:, 2] < 1.5)))}
op = torch.optim.Adam([dict(params=[x], lr=.03), dict(params=[idt], lr=.02)]); WT = dict(l_wrist=5., r_wrist=5., l_foot=4., r_foot=4., l_eye=4., r_eye=4., l_lowarm=2., r_lowarm=2., l_uparm=1.5, r_uparm=1.5, l_upleg=.5, r_upleg=.5, l_lowleg=.8, r_lowleg=.8, l_ball=1., r_ball=1., l_index=.6, r_index=.6, nose=2.)
reg = T_([0. if "root" in PN[i] else .02 if any(t in PN[i] for t in ("uparm", "elbow", "lowarm", "knee", "upleg")) else .25 if i in SCALE else .9 if "spine" in PN[i] or "neck" in PN[i] or "head" in PN[i] or "clavicle" in PN[i] else .25 if isf(PN[i]) else .15 for i in fr.tolist()]); kd = cKDTree(SP); dom = SI[np.arange(len(SI)), SW.argmax(1)] if SI.ndim == 2 else None; bare = np.array([isf(JN[d]) or "wrist" in JN[d] and "twist" not in JN[d] for d in dom]); headv = np.array([own[JN[d]] == "c_head" for d in dom]); sub = np.arange(0, len(SI), 3); IT = 420; fing = T_([1. if isf(PN[i]) else 0. for i in fr.tolist()])
ACT = json.load(open(OUT + "/look.json")) if os.path.exists(OUT + "/look.json") else {}
for it in range(IT):
    if it == int(IT * .7): [g.__setitem__("lr", g["lr"] * .3) for g in op.param_groups]
    xx = x * (1 - fing) if it < 180 else x; t = torch.zeros(204).index_put((fr,), xx); v, s = body(t[None], idt[None]); v, j = v[0], (s[0, :, :3] / 100) @ AX.T; loss = 0
    for k, m in marks.items():
        if k not in WT: continue
        if k == "nose": p = v[cand["nose"]]
        elif k.endswith("_index"): p = (j[JN.index(k + "1")] + j[JN.index(k + "3")]) / 2
        else: p = j[JN.index(k)]
        w = WT[k] * (8. if m.get("own") else 1. / (1 + (m["off"] / .03) ** 2)); loss = loss + w * (torch.sqrt(((p - T_(m["at"])) ** 2).sum() + 1e-5)) * (6. if it > 120 else 10.)
    loss = loss + (reg * x ** 2).sum() * 1.5 + .05 * (idt ** 2).sum() + 30 * (torch.relu(LO - t) ** 2 + torch.relu(t - HI) ** 2)[6:].sum() + 300 * (v[:, 2].min() - .012) ** 2
    if it >= 90:          # under the clothes the body stays inside; hands and face lie on the surface
        if it % 10 == 0:
            q = v.detach().numpy()[sub].astype(float); d, ii = kd.query(q, k=5); ok = d[:, 0] < .30; pt, nt = T_(SP[ii].mean(1)), T_(un(SN[ii].mean(1))); near = (d[:, 0] < (.035 if it > 250 else .06)) & (bare[sub] | headv[sub]); tb, tn = T_(ok * 1.), T_(near * 1.); th_w = T_(bare[sub] * 1.)
        g = ((v[sub] - pt) * nt).sum(1); loss = loss + (torch.relu(g + .006) * tb * (1 - tn)).mean() * 260 + (torch.sqrt(g ** 2 + 1e-6) * tn * (1 + 3 * th_w)).mean() * 120
    op.zero_grad(); loss.backward(); op.step()
with torch.no_grad(): t = torch.zeros(204).index_put((fr,), x); v, s = body(t[None], idt[None]); g = ((v[0][sub] - pt) * nt).sum(1); R, P = bones(t[None])
miss = {k: round(float(np.linalg.norm(((s[0, JN.index(k), :3] / 100) @ AX.T).numpy() - m["at"]) * 1000)) for k, m in marks.items() if k in JN}; print("joint against picture, mm", miss); print("body outside the clothes", round(float((g[~near] > .004).float().mean()), 3), "of points, at most mm", round(float(g[~near].max()) * 1000), "| face and hands off the surface, median mm", round(float(g[near].abs().median()) * 1000, 1), "|", round(time.time() - T0), "s")
q_ = np.random.default_rng(0).permutation(len(SP))[:160000]; np.savez(OUT + "/fit.npz", seen=SP[q_].astype(np.float32), bind=t.numpy(), ident=idt.detach().numpy(), R=R[0].numpy(), P=P[0].numpy(), BV=v[0].numpy(), j=((s[0, :, :3] / 100) @ AX.T).numpy()); json.dump({k: m["at"].round(4).tolist() for k, m in marks.items()}, open(OUT + "/found.json", "w"))
# ---- picture to judge it by
im = []
for a, vw, L in shots:
    if a not in (0, 45, 90): continue
    p = Image.fromarray((vw["im"] * .55 + 60).astype(np.uint8)); d = ImageDraw.Draw(p); pr = lambda q: ((q - vw["c"]) @ vw["r"] * vw["k"] + vw["px"] / 2, vw["px"] / 2 - (q - vw["c"]) @ vw["u"] * vw["k"]); JP = P[0].numpy()
    for b in range(NB):
        if KP[b] >= 0: f = isf(KEEP[b]); d.line([pr(JP[KP[b]]), pr(JP[b])], fill=(30, 200, 255) if f else (255, 200, 60), width=2 if f else 5)
    for k, m in marks.items(): x_, y_ = pr(m["at"]); d.ellipse((x_ - 4, y_ - 4, x_ + 4, y_ + 4), outline=(255, 40, 40), width=2)
    im.append(np.asarray(p)[:, 200:700])
Image.fromarray(np.concatenate(im, 1)).resize((1000, int(1000 * 900 / 1500))).save(OUT + "/fit.jpg", quality=88)
