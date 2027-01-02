"""clips.py : recorded movement of real people for any Person.
  python clips.py find "walk"                            what the CMU collection has (number, words)
  python clips.py walk PERSON_DIR OUT.npz SECONDS [--clip 35_12] [--stride .8] [--slow 1.08] [--roll .3 --turn .5 --calm .35; all 1 = as recorded]     an even, quiet, upright walk that can go on for ever, measured
  python clips.py take PERSON_DIR OUT.npz CLIP FROM TO     any other recording: sitting, turning, tai chi, marching ...
  python clips.py measure PERSON_DIR CLIP.npz              sway, tilt, sliding feet, shoulders against healthy people"""
from core import *; import urllib.request; from scipy.ndimage import gaussian_filter1d as gf1
def words(): return {l.split("\t")[0].strip(): l.split("\t")[-1].strip() for l in open(DATA + "/index.txt", encoding="latin1") if "\t" in l and "_" in l.split("\t")[0]}
def clip(c):
    f = f"{DATA}/clips/{c}.bvh"
    if not os.path.exists(f): open(f, "wb").write(urllib.request.urlopen(f"https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/master/data/{int(c.split('_')[0]):03d}/{c}.bvh", timeout=90).read())
    return f
def read(f):
    L = open(f, errors="ignore").read().split("\n"); nm, par, off, ch, st, i = [], [], [], [], [], 0
    while not L[i].startswith("MOTION"):
        t = L[i].split(); i += 1
        if not t: continue
        if t[0] in ("ROOT", "JOINT", "End"): nm.append(t[1] if t[0] != "End" else nm[-1] + "_end"); par.append(st[-1] if st else -1); st.append(len(nm) - 1); off.append([0, 0, 0]); ch.append([])
        elif t[0] == "OFFSET": off[st[-1]] = [float(x) for x in t[1:4]]
        elif t[0] == "CHANNELS": ch[st[-1]] = t[2:]
        elif t[0] == "}": st.pop()
    n = int(L[i + 1].split()[1]); dt = float(L[i + 2].split()[-1]); m = np.array([l.split() for l in L[i + 3:i + 3 + n] if l.strip()], float); N = len(m); P = np.zeros((N, len(nm), 3)); R = np.tile(np.eye(3), (N, len(nm), 1, 1)); c = 0
    for j in range(len(nm)):
        q = np.tile(np.eye(3), (N, 1, 1)); t = np.tile(np.array(off[j], float), (N, 1))
        for h in ch[j]:
            v = m[:, c]; c += 1; a = "XYZ".index(h[0])
            if h.endswith("position"): t[:, a] = v
            else: w = np.zeros((N, 3)); w[:, a] = np.radians(v); q = q @ rodrigues(w)
        p = par[j]
        if p < 0: P[:, j] = t; R[:, j] = q
        else: R[:, j] = R[:, p] @ q; P[:, j] = P[:, p] + (R[:, p] @ t[..., None])[..., 0]
    return nm, P, R, 1 / dt
B2 = np.array([[1., 0, 0], [0, 0, -1], [0, 1, 0]]); SRC = {"Hips": "Hips", "LeftLeg": "LeftUpLeg", "LeftShin": "LeftLeg", "LeftFoot": "LeftFoot", "LeftToe": "LeftToeBase", "Chest": "Spine1", "Head": "Head", "LeftArm": "LeftArm", "LeftForeArm": "LeftForeArm", "LeftHand": "LeftHand"}; SRC.update({k.replace("Left", "Right"): v.replace("Left", "Right") for k, v in SRC.items() if "Left" in k})
def follow(p, c, a, b, stride=1., slow=1., upright=True, roll=.8, turn_=1., calm=1., out=.05, fps=24, steps=300):
    """the recording laid on the person. upright: his own carriage, only what the man does with it is taken over; otherwise also his leaning, sitting, bending"""
    nm, X, R, f0 = read(clip(c)); X = gf1(X @ B2.T * .056444, .035 * f0, axis=0, mode="nearest"); W = gf1(B2 @ R @ B2.T, .035 * f0, axis=0, mode="nearest"); U, _, Vt = np.linalg.svd(W); W = U @ Vt; b = min(b, len(X) / f0 - .05); i = np.clip(((np.arange(int((b - a) * fps * slow)) / (fps * slow) + a) * f0).round().astype(int), 0, len(X) - 1); J = {k: nm.index(v) for k, v in SRC.items()}; X = {k: X[i, j] for k, j in J.items()}; W = {k: W[i, j] for k, j in J.items()}; N = len(i); P0, R0 = p.p0, p.r0
    mid = (X["LeftLeg"] + X["RightLeg"]) / 2; d = mid[-1] - mid[0]; face = np.array([0, -1., 0]) @ W["Hips"][0].T; d = d if np.linalg.norm(d[:2]) > .8 else face; Q = rz(-math.atan2(d[0], -d[1])); o = mid[0] * [1, 1, 0]; X = {k: (v - o) @ Q.T for k, v in X.items()}; W = {k: Q @ v for k, v in W.items()}; D = lambda u, v: np.linalg.norm(P0[K[u]] - P0[K[v]]); l = lambda u, v: np.median(np.linalg.norm(X[u] - X[v], axis=1)); g = (D("l_upleg", "l_lowleg") + D("l_lowleg", "l_foot")) / (l("LeftLeg", "LeftShin") + l("LeftShin", "LeftFoot")); X = {k: v * g for k, v in X.items()}
    toe = {s: X[s + "Toe"] - X[s + "Foot"] for s in ("Left", "Right")}
    for k in ("Hips", "LeftLeg", "RightLeg", "LeftShin", "RightShin", "LeftFoot", "RightFoot"): X[k] = X[k] * [1, stride, 1]
    low = np.mean([np.percentile(X[s + "Foot"][:, 2], 8) for s in ("Left", "Right")]); dz = (P0[K["l_foot"], 2] + P0[K["r_foot"], 2]) / 2 - low; X = {k: v + [0, 0, dz] for k, v in X.items()}
    def turn(n):
        r = W[n]
        if not upright: return r
        U, _, V_ = np.linalg.svd(r.mean(0)); m = U @ np.diag([1, 1, np.linalg.det(U @ V_)]) @ V_; return rodrigues(logm(r @ m.T) * [.45 if calm < 1 else 1., roll, turn_])
    # the person's own stand may be turned or bent: an upright one is taken as the measure
    up0 = {n: REST[n] for n in ("root", "c_spine3", "c_head")}; ori = {"root": turn("Hips"), "c_spine3": turn("Chest"), "c_head": turn("Head")}; hm = (X["LeftLeg"] + X["RightLeg"]) / 2; hb = (P0[K["l_upleg"]] + P0[K["r_upleg"]]) / 2
    if upright: hm[:, 0] = hm[:, 0].mean() + (hm[:, 0] - hm[:, 0].mean()) * roll; leg = D("l_upleg", "l_lowleg") + D("l_lowleg", "l_foot"); k_ = np.arange(N); ln = np.polyval(np.polyfit(k_, hm[:, 1], 1), k_); hm[:, 1] = ln + (hm[:, 1] - ln) * calm; hm[:, 2] = hm[:, 2].mean() + (hm[:, 2] - hm[:, 2].mean()) * (.5 + .5 * calm); hm[:, 2] += min(hb[2], P0[K["l_foot"], 2] + leg * .995) - hm[:, 2].max() - .010
    dr, hang = {}, {"l_": un(np.array([.14, -.06, -1.])), "r_": un(np.array([-.14, -.06, -1.]))}
    for s, S in (("l_", "Left"), ("r_", "Right")):
        for n, A_, B_ in ((s + "uparm", S + "Arm", S + "ForeArm"), (s + "lowarm", S + "ForeArm", S + "Hand")):
            v = un(X[B_] - X[A_])
            if upright: v = v + (hang[s] + ([0, -.10, 0] if "lowarm" in n else 0) - v.mean(0)) * [1., .55, .3]
            v[:, 0] += (1 if s == "l_" else -1) * out * .6; dr[n] = T_(un(v))
    nxt = dict(l_uparm="l_lowarm", l_lowarm="l_wrist", r_uparm="r_lowarm", r_lowarm="r_wrist"); start = relaxed(p, N); sh = T_(hm - hb) @ AX; ty = PN.index("root_tx")
    for c_ in range(3): start[:, ty + c_] += sh[:, c_] * 10
    foot, tdir = {}, {}
    for s, S in (("l_", "Left"), ("r_", "Right")): foot[s] = T_(X[S + "Foot"]); v = un(toe[S]); i_ = X[S + "Foot"][:, 2] < np.percentile(X[S + "Foot"][:, 2], 25); m = un(v[i_].mean(0)); b0 = un(P0[K[s + "ball"]] - P0[K[s + "foot"]]); q = between(m, un(np.array([m[0], m[1], b0[2] / np.linalg.norm(b0[:2]) * np.linalg.norm(m[:2])]))); tdir[s] = T_(v @ q.T)
    HM = T_(hm); OR = {n: T_(v @ up0[n]) for n, v in ori.items()}; z0 = np.zeros(N)
    def loss(R, P, th):
        L = (((P[:, K["l_upleg"]] + P[:, K["r_upleg"]]) / 2 - HM) ** 2).sum(1).mean() * 1600 + 6000 * p.shoulders(R, P, z0 + .003, z0)
        if upright and calm < 1: L = L + ((P[:, K["c_head"], 0] - HM[:, 0].mean()) ** 2).mean() * 900 + ((P[:, K["c_spine3"], 0] - HM[:, 0].mean()) ** 2).mean() * 900          # head and breast go straight ahead
        for s in ("l_", "r_"): L = L + ((P[:, K[s + "foot"]] - foot[s]) ** 2).sum(1).mean() * 3000; q = P[:, K[s + "ball"]] - P[:, K[s + "foot"]]; L = L + (1 - (q / q.norm(dim=1, keepdim=True) * tdir[s]).sum(1)).mean() * 12
        for n, v in OR.items(): L = L + ((R[:, K[n]] - v) ** 2).sum((1, 2)).mean() * dict(root=40., c_spine3=20., c_head=12.)[n]
        if upright: L = L + sum(((R[:, K[q + "wrist"]] - T_(HANGHAND[q])) ** 2).sum((1, 2)).mean() for q in ("l_", "r_")) * 1.5
        for n, c in nxt.items(): q = P[:, K[c]] - P[:, K[n]]; L = L + (1 - (q / q.norm(dim=1, keepdim=True) * dr[n]).sum(1)).mean() * 8
        return L
    th, l_ = p.solve(N, loss, start, steps); return th
def relaxed(p, N):
    """from the figure's own stand to arms that hang and hands at ease"""
    b = p.bind.repeat(N, 1).clone(); H = dict(index1_rz=.27, index2_rz=.40, index3_rz=.18, middle1_rz=.37, middle2_rz=.53, middle3_rz=.25, ring1_rz=.43, ring2_rz=.59, ring3_rz=.27, pinky1_rz=.46, pinky2_rz=.53, pinky3_rz=.25, index1_ry=-.055, ring1_ry=.085, pinky1_ry=.145, thumb0_rz=.30, thumb0_ry=-.16, thumb1_rz=.18, thumb2_rz=.20, thumb3_rz=.16)
    for s in ("l_", "r_"):
        for k, v in H.items(): b[:, PN.index(s + k)] = v
    return b
def endless(th, sec, fps=24):
    n = len(th); nr = list(range(6, 136)); best = None
    for a in range(0, n - 20):
        for b in range(a + 20, min(a + 38, n - 4)):
            d = np.abs(th[a:a + 4][:, nr] - th[b:b + 4][:, nr]).sum() / 4 + 3 * np.abs(np.diff(th[a:a + 4][:, nr], axis=0) - np.diff(th[b:b + 4][:, nr], axis=0)).sum()
            if best is None or d < best[0]: best = (d, a, b)
    d, a, b = best; T = b - a; tz = [PN.index("root_tx"), PN.index("root_tz")]; cyc = th[a:b].copy(); dx = th[b][tz] - th[a][tz]; err = th[b] - th[a]; err[tz] = 0; u = np.arange(T) / T; cyc -= (u[:, None] - .5) * err[None]; cyc[:, tz[0]] -= u * dx[0]; N = int(sec * fps); o = np.array([cyc[i % T] for i in range(N)]); o[:, tz[1]] += np.arange(N) // T * dx[1]; return o, T
def measure(p, th, say=True):
    G, R, P = p.mats(th); N = len(th); t = np.arange(N) / 24.; det = lambda x: x - np.polyval(np.polyfit(t, x, 1), t); hp = (P[:, K["l_upleg"]] + P[:, K["r_upleg"]]) / 2; d = hp[-1, :2] - hp[0, :2]; go = np.linalg.norm(d); d = d / go if go > .5 else np.array([0, -1.]); s = np.array([-d[1], d[0]]); up = lambda n: (R[:, K[n]] @ REST[n].T)[:, :, 2]; roll = lambda n: np.degrees(np.arcsin(np.clip(up(n)[:, :2] @ s, -1, 1))); f_ = (R[:, K["root"]] @ REST["root"].T)[:, :, 0]; yaw = np.degrees(np.unwrap(np.arctan2(f_[:, 1], f_[:, 0])))
    rel = lambda n: np.einsum("nij,ni->nj", G[:, K["c_spine3"]][:, :, :3], P[:, K[n]] - P[:, K["c_spine3"]])[:, 2] - (p.p0[K[n]] - p.p0[K["c_spine3"]])[2]; hd = P[:, K["c_head"]]; o = dict(speed=round(float(go / t[-1]), 2), hips_sideways_cm=round(float(np.ptp(det(hp[:, :2] @ s)) * 100), 1), head_sideways_cm=round(float(np.ptp(det(hd[:, :2] @ s)) * 100), 1), trunk_tilt_deg=round(float(np.abs(det(roll("c_spine3"))).max()), 1), pelvis_tilt_deg=round(float(np.abs(det(roll("root"))).max()), 1), pelvis_turn_deg=round(float(np.ptp(det(yaw))), 1), shoulders_up_cm=round(float(max(np.ptp(rel("l_uparm")), np.ptp(rel("r_uparm"))) * 100), 1))
    ok = o["hips_sideways_cm"] < 3 and o["head_sideways_cm"] < 2 and o["trunk_tilt_deg"] < 1.5 and o["pelvis_turn_deg"] < 10 and o["shoulders_up_cm"] < 2; say and print(o, "GOOD" if ok else "NOT GOOD: a walk should have hips < 3 cm, head < 2, trunk < 1.5 deg, pelvis turn < 10, shoulders < 2"); return o
if __name__ == "__main__":
    A = sys.argv[1:]; opt = lambda k, d: type(d)(A[A.index("--" + k) + 1]) if "--" + k in A else d
    if A[0] == "find": [print(k, v) for k, v in words().items() if all(w in v.lower() for w in A[1].lower().split())]
    elif A[0] == "walk": p = Person(A[1]); th = follow(p, opt("clip", "35_12"), opt("from", 0.), opt("to", 2.9), opt("stride", .8), opt("slow", 1.08), roll=opt("roll", .30), turn_=opt("turn", .50), calm=opt("calm", .35)); th, T = endless(th, float(A[3])); measure(p, th); np.savez(A[2], th=th, cycle=T, G=p.mats(th)[0].astype(np.float32)); print("steps repeat every", T, "frames")
    elif A[0] == "take": p = Person(A[1]); th = follow(p, A[3], float(A[4]), float(A[5]), upright=False, roll=1.); measure(p, th); np.savez(A[2], th=th, G=p.mats(th)[0].astype(np.float32))
    elif A[0] == "measure": measure(Person(A[1]), np.load(A[2])["th"])
