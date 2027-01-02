"""hang.py FIGURE.npz PERSON_DIR [rules.json] : which bones every part of the figure hangs on -> PERSON_DIR/rig.npz
  Found by itself: skin and close clothes follow the body; small hard pieces (plates, buttons, nails) move as one; what goes round both legs is a skirt or a cloak; what sits on the head stays on it; swords and poles stay stiff.
  rules.json overrules by name: {"cape": "skirt", "sword": "c_spine0", "hat": "c_head", "robe": "close"}  (beginning of the object's name -> skirt | close | stiff | name of a bone)"""
from core import *; from scipy.spatial import cKDTree; from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
X, D = sys.argv[1:3]; z = np.load(X); names = [str(n) for n in z["names"]]; f = np.load(D + "/fit.npz"); P = f["P"].astype(float); BV = f["BV"].astype(float); RULE = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else {}
HANG, NW = NB, NB + 1; BW = np.zeros((len(BV), NW)); [np.add.at(BW, (np.arange(len(BV)), OWN[SI[:, c]]), SW[:, c]) for c in range(SI.shape[1])]; BW /= BW.sum(1, keepdims=True); kd = cKDTree(BV); at = lambda n: P[K[n]]
hip = (at("l_upleg") + at("r_upleg")) / 2; knee = (at("l_lowleg") + at("r_lowleg")) / 2; neck, head = at("c_neck"), at("c_head"); legs = [K[q + b] for q in ("l_", "r_") for b in ("upleg", "lowleg", "foot", "ball")]; arms = [i for n, i in K.items() if any(t in n for t in ("uparm", "lowarm", "wrist")) or isf(n)]; lk = cKDTree(BV[np.isin(BW.argmax(1), legs)]); ax = at("l_upleg") - at("r_upleg"); ax[2] = 0; half = np.linalg.norm(ax) / 2; ax = ax / (2 * half); hold = {}
def near(V, k=10): d, i = kd.query(V, k=k); w = 1 / (d + .003) ** 2; w /= w.sum(1, keepdims=True); return np.einsum("nk,nkb->nb", w, BW[i]) if len(V) * k < 4e6 else np.concatenate([near(v, k) for v in np.array_split(V, len(V) * k // int(3e6) + 1)])
trunkv = np.flatnonzero(~np.isin(BW.argmax(1), arms)); kt = cKDTree(BV[trunkv])
def sleeves(W, F, V, cp):
    """cloth before the belly lies near the folded hands but is no sleeve: a sleeve looks away from the arm it is round"""
    N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N = un(np.stack([np.bincount(F.ravel(), np.repeat(N[:, a], 3), len(V)) for a in range(3)], 1)); nc = cp.max() + 1; c = np.stack([np.bincount(cp, V[:, a]) for a in range(3)], 1) / np.bincount(cp)[:, None]; sg = np.sign(np.bincount(cp, ((V - c[cp]) * N).sum(1)))[cp]; N = N * sg[:, None]
    best = np.full(len(V), 9.); out_ = np.zeros((len(V), 3))
    for q in ("l_", "r_"):
        for a, b in (("uparm", "lowarm"), ("lowarm", "wrist")): A, B = at(q + a), at(q + b); u = np.clip(((V - A) @ (B - A)) / ((B - A) @ (B - A)), 0, 1.25); v = V - (A + u[:, None] * (B - A)); d = np.linalg.norm(v, axis=1); m = d < best; best[m] = d[m]; out_[m] = v[m] / np.maximum(d[m], 1e-6)[:, None]
    g = S_(((N * out_).sum(1) + .15) / .5); near_ = S_((.045 - best) / .02); g = np.maximum(g, near_ * .6)[:, None]; i = np.array(arms); fing = [K[k] for k in K if isf(k)]; W = W.copy()
    for q in ("l_", "r_"): w = [K[k] for k in K if k[:2] == q and (isf(k) or k.endswith("_wrist"))]; W[:, K[q + "wrist_twist"]] += W[:, w].sum(1); W[:, w] = 0          # clothes do not follow the fingers
    d, j = kt.query(V, k=8); w = 1 / (d + .004) ** 2; w /= w.sum(1, keepdims=True); T = np.einsum("nk,nkb->nb", w, BW[trunkv[j]]); arm = W[:, i].sum(1, keepdims=True)
    # along the cloth itself: does it come down from the arm or from the trunk?
    from scipy.sparse.csgraph import dijkstra
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); le = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1) + 1e-6; A_ = coo_matrix((np.r_[le, le], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(V),) * 2).tocsr(); A_.sum_duplicates(); far_ = np.min([np.linalg.norm(V - at(q + "uparm"), axis=1) for q in ("l_", "r_")], 0); upper = np.min([np.linalg.norm(V - at(q + "uparm") - np.clip(((V - at(q + "uparm")) @ (at(q + "lowarm") - at(q + "uparm"))) / ((at(q + "lowarm") - at(q + "uparm")) ** 2).sum(), .45, 1)[:, None] * (at(q + "lowarm") - at(q + "uparm")), axis=1) for q in ("l_", "r_")], 0)
    sa = np.flatnonzero((upper < np.percentile(upper, 3) + .03) & (upper < .09) & (g[:, 0] > .8)); st = np.flatnonzero((W[:, i].sum(1) < .02) & (best > .13))
    if len(sa) > 20 and len(st) > 20:
        da = dijkstra(A_, indices=sa[:: max(1, len(sa) // 400)], min_only=True); dt = dijkstra(A_, indices=st[:: max(1, len(st) // 1500)], min_only=True); ok = np.isfinite(da) & np.isfinite(dt); s_ = S_((dt - da) / .10 + .5)[:, None]; av = np.flatnonzero(np.isin(BW.argmax(1), [b for b in arms if not isf(KEEP[b])])); ka = cKDTree(BV[av]); d, j = ka.query(V, k=8); w = 1 / (d + .006) ** 2; w /= w.sum(1, keepdims=True); Ar = np.einsum("nk,nkb->nb", w, BW[av[j]])
        for q in ("l_", "r_"): w = [K[k] for k in K if k[:2] == q and (isf(k) or k.endswith("_wrist"))]; Ar[:, K[q + "wrist_twist"]] += Ar[:, w].sum(1); Ar[:, w] = 0
        keepn = S_((.15 - far_) / .06)[:, None]; B_ = Ar * s_ + T * (1 - s_); W2 = W * keepn + B_ * (1 - keepn); X2 = W.copy(); X2[:, i] *= g; X2 += T * arm * (1 - g); return np.where(ok[:, None], W2, X2)
    W[:, i] *= g; return W + T * arm * (1 - g)
def smooth(W, F, V, mm=12.):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); l = np.median(np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1)) * 1000; n = len(V); A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr(); A.data[:] = 1; g = np.maximum(np.asarray(A.sum(1)).ravel(), 1)[:, None]
    for _ in range(int(np.clip((mm / max(l, .3)) ** 2 * 1.5, 2, 60))): W = .4 * W + .6 * (A @ W) / g
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)
def skirt(V, W):
    """upper part with the hips, lower down more and more with the thighs; what hangs far from the legs (a cloak) less"""
    d, _ = lk.query(V); t = S_((hip[2] + .02 - V[:, 2]) / .27) * .96 * np.exp(-np.clip(d - .05, 0, None) / .07); l = S_(((V - hip) @ ax + half * 1.1) / (half * 2.2)); o = np.zeros_like(W); o[:, K["l_upleg"]] = t * l; o[:, K["r_upleg"]] = t * (1 - l); r = S_((hip[2] + .03 - V[:, 2]) / .12); o[:, K["root"]] = (1 - t) * (1 - r); o[:, HANG] = (1 - t) * r; u = S_((hip[2] + .10 - V[:, 2]) / .12)[:, None]; return o * u + W * (1 - u)
one = lambda b, n: np.eye(NW)[K[b]][None].repeat(n, 0)
# swords, poles, quivers: what has one first name and is long and thin together stays stiff together
stiff = {}
for g in {n.split(".")[0] for n in names}:
    m = [i for i, n in enumerate(names) if n.split(".")[0] == g and len(z[f"f{i}"])]
    if not m: continue
    Q = np.concatenate([z[f"v{i}"] for i in m]).astype(float); q = Q[:: max(1, len(Q) // 3000)]; sv = np.linalg.svd(q - q.mean(0), compute_uv=False)
    run = np.sort((Q - Q.mean(0)) @ np.linalg.svd(q - q.mean(0), full_matrices=False)[2][0])
    if np.ptp(Q, 0).max() > .35 and np.diff(run).max() < .12 and sv[1] / sv[0] < .16 and Q[:, 2].min() < head[2] - .1: t = Q[np.argsort(np.linalg.norm(Q - np.array([Q[:, 0].mean(), Q[:, 1].mean(), hip[2] + .05]), axis=1))[:200]]; w = near(t).mean(0); w[arms + legs] = 0; stiff[g] = w / w.sum() if w.sum() > .05 else np.eye(NW)[K["root"]]
out = {}; log = {}; kinds = {}; ks = cKDTree(f["seen"].astype(float)); low_b = legs + [K["root"], K["c_spine0"], K["c_spine1"]]
for i, n in enumerate(names):
    V = z[f"v{i}"].astype(float); F = z[f"f{i}"]; rule = next((r for k, r in RULE.items() if n.startswith(k)), None); kind = "close"; lo, hi_ = V.min(0), V.max(0)
    if not len(F):          # hair: by the root of every hair; long hair passes from the head to the back
        c = z[f"c{i}"]; _, a = np.unique(c, return_index=True); root = V[a][c]; onhead = root[:, 2] > neck[2] - .02; h = S_((V[:, 2] - (neck[2] - .12)) / .13) * onhead; W = near(V[a], 4)[c]; W = one("c_head", len(V)) * h[:, None] + one("c_spine3", len(V)) * ((1 - h) * onhead)[:, None] + W * (~onhead)[:, None]; kind = "hair"
    else:
        e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]]]); cp = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(V),) * 2), directed=False)[1]; nc = cp.max() + 1; bb = np.stack([[np.full(nc, 9.), np.full(nc, -9.)] for _ in range(3)], -1)
        for a in range(3): np.minimum.at(bb[0, :, a], cp, V[:, a]) if 0 else None
        mn, mx = np.full((nc, 3), 9.), np.full((nc, 3), -9.); [(np.minimum.at(mn[:, a], cp, V[:, a]), np.maximum.at(mx[:, a], cp, V[:, a])) for a in range(3)]; ext = (mx - mn).max(1); cen = np.stack([np.bincount(cp, V[:, a]) for a in range(3)], 1) / np.bincount(cp)[:, None]
        zb = max(lo[2], knee[2] - .05); band = (V[:, 2] >= zb) & (V[:, 2] < zb + .15) & (zb < hip[2] - .12); x = (V[band] - hip) @ ax; around = band.sum() > 20 and (np.abs(x) < .03).sum() > 3 and x.min() < -.05 and x.max() > .05
        W = near(V); wide = np.ptp(V, 0).max() > .2 and W[:, arms].sum(1).mean() < .5
        if wide and (W[:, arms].sum(1) > .3).any() and (W[:, arms].sum(1) < .3).any(): W = sleeves(W, F, V, cp)
        if rule in K: W = one(rule, len(V)); kind = rule
        elif rule == "stiff" or (rule is None and n.split(".")[0] in stiff): W = stiff.get(n.split(".")[0], np.eye(NW)[K["root"]])[None].repeat(len(V), 0); kind = "stiff"
        elif rule is None and lo[2] > head[2] - .045 and np.abs(V[:, :2].mean(0) - head[:2]).max() < .16: W = one("c_head", len(V)); kind = "head"
        elif rule == "skirt" or (rule is None and around): W = skirt(V, W); W = smooth(W, F, V, 16.); kind = "skirt"
        else:
            hb = [K[k] for k in K if isf(k) or k.endswith("_wrist")]; h_ = W[:, hb].sum(1)
            if h_.mean() > .5 and np.ptp(V, 0).max() < .34:          # a hand as one thing: left or right is decided for the whole, so that folded hands come apart cleanly
                left = [K[k] for k in K if k[:2] == "l_"]; s_ = "l_" if W[:, left].sum() > W.sum() / 2 else "r_"; own_ = np.flatnonzero(np.array([KEEP[b][:2] == s_ and (isf(KEEP[b]) or "wrist" in KEEP[b] or "lowarm" in KEEP[b]) for b in BW.argmax(1)])); k2 = cKDTree(BV[own_]); d2, i2 = k2.query(V, k=6); w2 = 1 / (d2 + .002) ** 2; w2 /= w2.sum(1, keepdims=True); W = np.einsum("nk,nkb->nb", w2, BW[own_[i2]]); far = S_((d2[:, 0] - .012) / .01)[:, None]; W = W * (1 - far) + one(s_ + "wrist", len(V)) * far; kind = "hand"
            hand = (V[:, 2] < 9) & (W[:, [K[k] for k in K if isf(k) or k.endswith("_wrist")]].sum(1) > .5); W = smooth(W, F, V, 12.) * (~hand)[:, None] + smooth(W if kind == "hand" else near(V, 5), F, V, 2.) * hand[:, None]
        L_i, R_i = [K[k] for k in K if k[:2] == "l_" and K[k] in arms], [K[k] for k in K if k[:2] == "r_" and K[k] in arms]; sl, sr = np.bincount(cp, W[:, L_i].sum(1)) / np.bincount(cp), np.bincount(cp, W[:, R_i].sum(1)) / np.bincount(cp); both = (sl + sr > .45) & (np.minimum(sl, sr) > .01) & (ext < .40)          # a cuff belongs to one side, even where the hands touch
        for q, mine, other in ((both & (sl >= sr), L_i, R_i), (both & (sl < sr), R_i, L_i)):
            m = q[cp]
            if m.any(): s_ = "l_" if mine is L_i else "r_"; lost = W[np.ix_(m, other)].sum(1); X_ = W[m]; X_[:, other] = 0; X_[:, K[s_ + "wrist_twist"]] += lost; W[m] = X_
        if kind in ("close", "skirt"):          # small hard pieces as one
            hard = (ext < .11) & (np.bincount(cp) > 3) if nc > 1 or ext[0] < .11 else np.zeros(nc, bool)
            if hard.any(): m = np.stack([np.bincount(cp, W[:, b]) for b in range(NW)], 1) / np.bincount(cp)[:, None]; q = hard[cp]; W[q] = m[cp[q]]; kind += "+pieces"
    ii = np.argsort(-W, 1)[:, :5]; w = np.take_along_axis(W, ii, 1); w /= np.maximum(w.sum(1, keepdims=True), 1e-9); out[f"w_{i}"] = w.astype(np.float32); out[f"i_{i}"] = ii.astype(np.int16); hid = (ks.query(V, distance_upper_bound=.009)[0] > .008) & (W[:, low_b].sum(1) > .6) if kind == "close" and len(F) and np.ptp(V, 0).max() > .5 else None
    if hid is not None and hid.any(): out[f"hide_{i}"] = np.flatnonzero(hid).astype(np.int32)
    log.setdefault(kind, []).append(n); kinds[i] = kind
tip = np.array([P[[K[c] for c in KEEP if KP[K[c]] == K[n]]].mean(0) if any(KP[K[c]] == K[n] for c in KEEP) else f["j"][[JN.index(c) for c in JN if PAR[JN.index(c)] == JN.index(n) and c.endswith("_null")]].mean(0) if any(PAR[JN.index(c)] == JN.index(n) and c.endswith("_null") for c in JN) else P[K[n]] + [0, 0, .03] for n in KEEP])
ii = np.argsort(-BW, 1)[:, :5]; w = np.take_along_axis(BW, ii, 1); np.savez(D + "/rig.npz", keep=KEEP, par=np.array(KP), R=f["R"], P=f["P"], tip=tip, bind=f["bind"], ident=f["ident"], BV=f["BV"], BF=F_ if (F_ := globals().get("F_b")) is not None else L_["faces"], w_body=(w / w.sum(1, keepdims=True)).astype(np.float32), i_body=ii.astype(np.int16), names=names, kinds=np.array([kinds[i] for i in range(len(names))]), **out)
for k, v in log.items(): print(f"{k:14}", len(v), " ".join(v[:14]), "..." if len(v) > 14 else "")
