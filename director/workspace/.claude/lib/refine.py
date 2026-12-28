"""Finishes a new realistic person after modelling: real.sh refine ID (part of 'model'). Everything it needs to know it measures on the person.

What the modelling leaves behind, and what is done here:
  skin     the head takes its colour from the picture of the face; shade of the painted hair, greys and specks leave the skin; own moles stay
  head     no hairs at the ends of the brows; the face reaches far enough over the head, whose surface is drawn up to it and lies deeper underneath
  neck     skin colour up to the jaw, no blue in the hair; it goes on to the inner side of the head, so that no gap is left behind the jaw
  cloth    where the picture does not show the cloth it was painted too dark: it gets the picture's colours; a lining closes holes at the collar
Shading and light belong to real_fix.py, which real_stage.py runs for people refined here; the finer acting to 'polish' in real.py.
Always starts from the originals in orig/. person.json may correct it: "refine": {"tone": [r,g,b], "soft": 0-1, "blush": 0-.1, "moles": [[x, y, mm]] measured from the middle between the eyes in distances of the eyes, y up, or [], "lining": false, "cloth": false}
"""
import json, os, shutil, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt as edt, find_objects, gaussian_filter as gf, label, median_filter, minimum_filter1d
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
KEEP = ["out/hero.npz", "out/asset_hero.npz", "out/strands_hero.npz", "in/hface_skin.png", "in/hface_design.png", "out/hface_base.png", "out/hfull_base.png"]
LUM = np.array([.3, .59, .11])
S = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))          # soft step
lin = lambda x: np.clip(x, 0, 1) ** 2.2
rgb = lambda x: [int(round(float(v) * 255)) for v in x]
def load(f): return np.array(Image.open(f).convert("RGB")).astype(float) / 255
def save(a, f): Image.fromarray((np.clip(np.nan_to_num(a, nan=.6), 0, 1) * 255).astype(np.uint8)).save(f)
def scaled(a, w, h, how=Image.BICUBIC): return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w, h), how))
def look_up(t, u): n, m = t.shape[:2]; return t[np.clip(((1 - u[:, 1]) * n).astype(int), 0, n - 1), np.clip((u[:, 0] * m).astype(int), 0, m - 1)]
def blur(a, mask, s):
    """Mean of what the mask allows; where there is little of it, of a wider neighbourhood."""
    def mean(s): w = gf(mask.astype(float), s); return np.stack([gf(a[..., c] * mask, s) / np.maximum(w, 1e-4) for c in range(3)], -1), np.clip((w - .06) / .12, 0, 1)[..., None]
    x, w = mean(s)
    if w.min() < 1: y, v = mean(s * 4); x = x * w + (y * v + np.median(a[mask], 0) * (1 - v)) * (1 - w)
    return x


class Refine:
    def __init__(self, folder):
        os.chdir(folder); o = Path("orig"); fresh = not o.exists(); o.mkdir(exist_ok=True)
        for f in KEEP: shutil.copy(f, o / Path(f).name) if fresh else shutil.copy(o / Path(f).name, f)
        self.who = json.loads(Path("person.json").read_text()); self.say = self.who.get("refine", {}); self.woman = self.who["gender"] == "female"; self.note = {}
        self.H, self.A, self.D = (dict(np.load(f)) for f in KEEP[:3]); A = self.A
        self.fv, self.f = A["fv"].astype(float), A["fade"].astype(float); self.eye = (A["eyeL"][:3] + A["eyeR"][:3]) / 2; self.dx, self.dz = np.abs(self.fv[:, 0] - self.eye[0]), self.fv[:, 2] - self.eye[2]
        self.uv = A["fduv"]; self.skin = load("in/hface_skin.png"); self.up = lambda p: p * float(self.H["s"]) + self.H["T"]          # coordinates of the head -> of the figure
        self.mouth = float(A["mouth"][2] - self.eye[2])

    def tone(self):
        """The colour of this skin: the even middle of cheeks, jaw and forehead."""
        c = look_up(np.stack([gf(self.skin[..., i], 12) for i in range(3)], -1), self.uv); dx, dz = self.dx, self.dz
        k = (self.f > .9) & (((dx > .022) & (dx < .058) & (dz < -.028) & (dz > -.095)) | ((dx < .040) & (dz > .048) & (dz < .066))); c = c[k]; l = c @ LUM; a, b = np.percentile(l, [40, 85]); t = np.median(c[(l >= a) & (l <= b)], 0)
        self.T = np.array(self.say["tone"], float) / 255 if "tone" in self.say else t; self.note["tone"] = rgb(self.T)

    def brows(self):
        """Small dark spots before the hairline were taken for hair: nothing grows there."""
        D, A = self.D, self.A; m, f = D["mask"].copy(), A["f"]; k = m > .10; e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]]]); e = e[k[e].all(1)]
        n, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(m),) * 2), False); big = np.bincount(lab[k], minlength=n).argmax(); near = cKDTree(self.fv[self.f > .02]); d = near.query(A["v"])[0]; z = A["v"][:, 2] - self.eye[2]
        spot = (k & (lab != big) & (d < .03)) | (k & (d < .004) & (np.abs(z - .03) < .035)); q = D["p"][:, :14]; dq = near.query(q.reshape(-1, 3))[0].reshape(-1, 14); zq = q[..., 2] - self.eye[2]
        bad = spot[D["bind"][:, 0]] | (((dq < .007) & (zq > -.03) & (zq < .055)).mean(1) > .5); m[spot] = 0; D["mask"] = m; self.note["hairs dropped"] = f"{bad.sum()} of {len(bad)}"
        for x in ("p", "bind", "tint", "stray"): D[x] = D[x][~bad]
        # gaps in the hair: blue above the eyes, dark on top and behind
        uv = np.zeros((len(m), 2)); uv[f.ravel()] = A["uv"].reshape(-1, 2); self.paint = c = look_up(load("out/hface_base.png"), uv); y = A["v"][:, 1] - self.eye[1]; gap = ((c[:, 2] > c[:, 0] + .015) & (z > 0) & (m > 0)) | ((c @ LUM < .30) & ((z > .045) | (y > .13)) & (z > -.10)); D["mask"] = np.where((d >= .006) & gap, 1., m).astype(np.float32)

    def head(self):
        """Colour and surface of the head round the face."""
        A, H, m, fv, f, dz = self.A, self.H, self.D["mask"], self.fv, self.f, self.dz; v = A["v"].astype(float)
        H["nc"] = np.clip(H["nc"] * (self.T / np.median(H["nc"], 0)) * .87, 0, 1).astype(np.float32); H["tone"] = self.T
        rim = fv[(f > .02) & (f < .98) & (dz > -.02)]; d, d2 = cKDTree(rim).query(v)[0], cKDTree(fv[f > .02]).query(v)[0]; z = v[:, 2] - self.eye[2]
        side = S((.002 - z) / .02) * S((self.eye[1] + .075 - v[:, 1]) / .015) * np.clip(1 - m / .25, 0, 1); add = np.maximum(S((.026 - d) / .014) * S((z + .02) / .02), S((.034 - d2) / .018) * S((v[:, 2] - A["chin"][2] + .03) / .02)) * np.clip(1 - m / .25, 0, 1)
        c, y = self.paint, v[:, 1] - self.eye[1]; grey = S((.20 - (c[:, 0] - c[:, 2]) / np.maximum(c[:, 0], .05)) / .10) * np.clip(1 - m / .25, 0, 1) * (cKDTree(v[m > .5]).query(v)[0] > .002) * (y > .045) * (y < .13) * (z < .018) * (z > -.075) * (np.abs(v[:, 0] - self.eye[0]) > .05); side = np.maximum(side, grey * .9)          # ears and temples with the grey of the hair on them
        dd, i = cKDTree(v).query((H["hv"] - H["T"]) / H["s"]); H["htint"] = np.maximum(H["htint"] * np.clip(1 - m[i] / .3, 0, 1), np.where(dd < .006, np.maximum(add, side)[i], 0)).astype(np.float32)
        # what the head still has below the chin that is not hair (a piece of its own neck or collar) is hidden: there the figure's neck begins
        low = (1 - S((v[:, 2] - A["chin"][2] + .042) / .014)) * (1 - S((m - .15) / .3)); self.note["pieces under the chin"] = int(((low > .5) & (A["throat"] > .5)).sum()); A["throat"] = (A["throat"] * (1 - low)).astype(np.float32)
        # normals of the face, outwards
        fq = A["fq"]; nn = np.zeros_like(fv); c = np.cross(fv[fq[:, 2]] - fv[fq[:, 0]], fv[fq[:, 3]] - fv[fq[:, 1]]); [np.add.at(nn, fq[:, j], c) for j in range(4)]; nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12
        mid = self.eye + [0, .08, 0]; t = np.flatnonzero((f > .02) & (f < .98) & (dz > -.06) & (np.linalg.norm(nn, axis=1) > .5)); nn[((fv - mid) * nn).sum(1) < 0] *= -1
        def onto(p, idx, k, soft): d, j = cKDTree(fv[idx]).query(p, k=k); w = 1 / (d + soft); N = (nn[idx][j] * w[..., None]).sum(1); return d, j, w / w.sum(1, keepdims=True), N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9), (fv[idx][j] * w[..., None]).sum(1) / w.sum(1, keepdims=True)
        # where one passes into the other the head is drawn up to the face
        d, _, _, N, P = onto(v, t, 6, .0015); gap = ((P - v) * N).sum(1) - .0004; w = S((.018 - d[:, 0]) / .012) * (np.abs(gap) < .009) * np.clip(1 - m / .25, 0, 1) * (((v - mid) * N).sum(1) > 0); v2 = v + N * (gap * w)[:, None]
        # the face reaches over every hole of the head
        F = A["f"]; e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); ue, n = np.unique(e, axis=0, return_counts=True); edge = ue[n == 1]; bd = np.unique(edge); bd = bd[cKDTree(fv).query(v[bd])[0] < .012]
        db = cKDTree(np.r_[v[bd], v[edge].mean(1)]).query(fv)[0]; dh = cKDTree(v[np.unique(F)]).query(fv)[0]; f2 = np.maximum(f, (1 - S((np.where(dh > .0032, -db, db) - .003) / .007)) * S((dz + .045) / .02)); self.note["face reaches farther"] = int((f2 - f > .2).sum())
        # under the face the head lies 4 mm deeper and never comes through
        d, j, w, N, P = onto(v2, np.arange(len(fv)), 4, .0008); full = (f2[j] * w).sum(1); inner = cKDTree(fv[f2 < .9]).query(P)[0]; g = ((P - v2) * N).sum(1) - .0042 * S((full - .90) / .08) * S(inner / .007)
        hit = (d[:, 0] < .012) & (full > .9) & (g < 0) & (g > -.012) & (((v2 - mid) * N).sum(1) > 0) & (fv[j[:, 0], 2] - self.eye[2] > -.115); A["v"] = (v2 + N * (g * hit)[:, None]).astype(np.float32); A["fade"] = f2.astype(np.float32); self.f = f2

    def shade(self):
        """First pass over the picture on the face: the shadow of the hair is evened out."""
        im, dx, dz, f, u, n = self.skin, self.dx, self.dz, self.A["fade"], self.uv, len(self.skin); X, Y = u[:, 0] * n, (1 - u[:, 1]) * n; k = (dx < .06) & (np.abs(dz) < .06); self.px = abs(np.polyfit(self.fv[k, 0], X[k], 1)[0])
        q = 8; small = np.asarray(Image.fromarray((im * 255).astype(np.uint8)).resize((n // q, n // q), Image.BOX)).astype(float) / 255; L = small @ LUM; yy, xx = np.mgrid[0:n // q, 0:n // q] * q; inside = (cKDTree(np.c_[X, Y][f > .3]).query(np.c_[xx.ravel(), yy.ravel()])[0].reshape(L.shape) / self.px) < .004
        sat = small[..., 0] - small[..., 1]; ref = np.median(L[inside]); ok = inside & (L > ref * .62) & (sat < np.percentile(sat[inside], 90)); s = .0085 * self.px / q; w = gf(ok * 1., s); low = np.where(w > .04, gf(L * ok, s) / np.maximum(w, 1e-3), ref)
        gain = np.clip((np.percentile(low[ok], 62) / low) ** (.72 if self.woman else .45), .85, 1.55); gain = 1 + (gain - 1) * np.clip(gf(inside * 1., 2.), 0, 1); self.skin = np.clip(im * scaled(gain, n, n)[..., None], 0, 1)

    def even(self):
        """Second pass: one skin from cheek to rim, brows, lids, lips, nostrils and own moles as painted."""
        A, T, im, fv, f, e = self.A, self.T, self.skin, self.fv, self.A["fade"], self.eye; N = len(im); X, Y = self.uv[:, 0] * N, (1 - self.uv[:, 1]) * N; ins = f > .5; pad = 120
        x0, x1, y0, y1 = max(0, int(X[ins].min()) - pad), int(X[ins].max()) + pad, max(0, int(Y[ins].min()) - pad), int(Y[ins].max()) + pad; I = im[y0:y1, x0:x1].copy(); h, w = I.shape[:2]; gy, gx = np.mgrid[y0:y1:6, x0:x1:6]
        d, i = cKDTree(np.c_[X, Y]).query(np.c_[gx.ravel(), gy.ravel()], k=4); wi = 1 / (d + 1.); wi /= wi.sum(1, keepdims=True); full = lambda a: scaled(a.reshape(gx.shape), w, h); q = (wi[..., None] * fv[i]).sum(1)
        sx = fv[:, 0] - e[0]; inner = (np.abs(sx) < .036) & (np.abs(self.dz - self.mouth) < .022) | (np.abs(sx) < .056) & (np.abs(self.dz) < .02); F = full((wi * f[i]).sum(1)); D = np.where(F < .5, 0, full(cKDTree(fv[(f > .05) & (f < .95) & ~inner]).query(q)[0])); DX, DZ = full(q[:, 0] - e[0]), full(q[:, 2] - e[2])
        k = (f > .9) & (np.abs(self.dz) < .09); a, b = np.polyfit(Y[k], self.dz[k], 1), np.polyfit(X[k], sx[k], 1); LZ = np.arange(y0, y1)[:, None] * a[0] + a[1]; LX = np.abs(np.arange(x0, x1)[None] * b[0] + b[1]); mz, px = self.mouth, self.px; on = F > .3; L = I @ LUM
        ax = np.abs(DX); brow = (ax < .066) & (DZ > .006) & (DZ < .046); lips = (LX < .036) & (np.abs(LZ - mz) < .020); eyes = (LX < .058) & (np.abs(LZ) < .020); nose = (ax < .022) & (DZ < mz * .37) & (DZ > mz * .77); feat = brow | (ax < .056) & (np.abs(DZ) < .018) | nose | lips
        # specks go; the clearest round ones in the picture of this person are moles, and are painted again at the end (the modelling has washed them out)
        def specks(L):
            loc = scaled(median_filter(np.asarray(Image.fromarray((L * 255).astype(np.uint8)).resize((w // 4, h // 4), Image.BOX)), 21) / 255., w, h); lab, _ = label(gf(((L < loc - .045) & on & ~feat).astype(float), 3) > .12); out = []
            for j, s in enumerate(find_objects(lab), 1):
                hh, ww = s[0].stop - s[0].start, s[1].stop - s[1].start; m = lab[s] == j
                if max(hh, ww) < .006 * px: out.append((float((loc - L)[s][m].max()) * (max(hh, ww) > .0010 * px) * (max(hh, ww) < .0040 * px) * (min(hh, ww) > .6 * max(hh, ww)) * (D[s].mean() > .010) * (abs(float(DX[s].mean())) < .060) * (abs(float(DX[s].mean())) > .034 or DZ[s].mean() > -.045 or DZ[s].mean() < -.125), s, j, float(DX[s].mean()), float(DZ[s].mean()), max(hh, ww) / px))
            return out, lab
        spots, lab = specks(L); bad = np.zeros_like(on)
        for q in spots: bad[q[1]] |= lab[q[1]] == q[2]
        pic = load("orig/hface_design.png") @ LUM; spots = specks(scaled(pic, N, N)[y0:y1, x0:x1])[0]; iod = abs(A["eyeL"][0] - A["eyeR"][0]); own = self.say.get("moles"); moles = [(1, 0, 0, x * iod, y * iod, mm / 1000) for x, y, mm in own] if own is not None else [q for q in sorted(spots, key=lambda q: -q[0])[:2] if q[0] > .10]
        self.note["spots"] = [(round(q[0], 3), round(q[3], 3), round(q[4], 3), round(q[5] * 1000, 1)) for q in sorted(spots, key=lambda q: -q[0])[:5]] + [("all", len(spots))]
        self.note["specks"] = len(lab[bad]) and int(len(np.unique(lab[bad]))); self.note["moles"] = [(round(q[3], 3), round(q[4], 3), round(q[0], 2)) for q in moles]
        ref = np.median(L[on]); bm = np.clip(gf((brow & (L < ref * .80) & (D > .004)).astype(float), 10) * 2.5, 0, 1) * S((LZ - .0125) / .005) * S((LX - .0085) / .004); good = on & ~bad & (L > np.median(L[on & ~feat]) * .62) & ~brow
        ba = np.clip(gf(bad * 1., 5) * 2.2, 0, 1)[..., None]; I = I * (1 - ba) + blur(I, good, 14.) * ba; wr = np.where(F < .5, 1 - bm, S((.021 - D) / .017) * (1 - bm)) * (1 - np.clip(gf((lips | eyes).astype(float), 14), 0, 1)); det = np.clip(I - gf(I, (12, 12, 0)), -.03, .03)
        I = I * (1 - wr[..., None]) + (T + det * np.clip(D / .01, 0, 1)[..., None]) * wr[..., None]
        # soft, even cheeks and a little colour
        soft, blush = self.say.get("soft", .62 if self.woman else .35), self.say.get("blush", .06 if self.woman else .015); half = np.abs(A["eyeL"][0] - A["eyeR"][0]) / 2; lid = (np.abs(LX - half) < .0165) & (np.abs(LZ) < .0125); lip = (LX < .031) & (np.abs(LZ - mz) < .0135); nos = (LX < .017) & (LZ < mz * .5) & (LZ > mz * .725)
        keep = np.maximum(np.clip(gf((lid | lip | nos).astype(float), 9) * 1.15, 0, 1), np.clip(gf((bm > .35).astype(float), 7) * 1.3, 0, 1))
        sk = (keep < .25) & (F > .5); lo, fine = blur(I, sk, .0060 * px), blur(I, sk, .0013 * px); Lm = lambda z: (z @ LUM)[..., None]; hue = T / (T @ LUM); l = Lm(lo); mid = np.median(l[sk]); nz = np.clip(gf(((LX < .021) & (LZ < .012) & (LZ > mz * .82)).astype(float), 14), 0, 1)[..., None]
        l = l + (np.maximum(l, mid * .97) - l) * (.65 - .50 * nz); base = l * (hue * .82 + lo / Lm(lo) * .18); s = base + (fine - lo) * (1 - soft * (1 - .7 * nz)) + (I - fine) * (.75 if self.woman else .9); s *= 1 + np.exp(-((LX - .040) / .017) ** 2 - ((LZ + .040) / .017) ** 2)[..., None] * blush * np.array([.55, -.55, -.35])
        ff = ((1 - keep) * np.clip(F * 2, 0, 1) * np.clip((F - .5) / .3, 0, 1))[..., None]; I = I * (1 - ff) + np.nan_to_num(s, nan=.6) * ff
        # greys beside the eye corner and under the brow: only their colour goes, the drawing stays
        lm = Lm(I); red = lambda a, b: (a - b) / np.maximum(I[..., 0], .05); g = (1 - np.clip((red(I[..., 0], I[..., 2]) - .10) / .14, 0, 1)) * (F > .4) * np.clip((lm[..., 0] - .22) / .12, 0, 1) * (1 - np.clip(gf(lip * 1., 6) * 1.2, 0, 1)); I = np.nan_to_num(I * (1 - g[..., None]) + lm * hue * g[..., None], nan=.6)
        if self.woman: lw = (np.clip(gf(lip * 1., 5), 0, 1) * np.clip((red(I[..., 0], I[..., 1]) - .30) / .10, 0, 1))[..., None]; lm = Lm(I); I = I * (1 - lw) + (lm * 1.07 + (I - lm) * .90) * lw          # light make-up
        for q in moles: m = np.clip((max(.0011, q[5] * .38) - np.hypot(DX - q[3], DZ - q[4])) / .0007, 0, 1)[..., None] * .8; I = I * (1 - m) + T * [.42, .33, .31] * m
        out = edt(F < .45); t = np.clip(out / 8, 0, 1)[..., None]; I = I * (1 - t) + T * t; im[y0:y1, x0:x1] = np.where((out < 90)[..., None], I, im[y0:y1, x0:x1]); save(im, "in/hface_skin.png")

    def neck(self):
        """Hair without blue, neck in skin colour and joined to the head."""
        A, H, D = self.A, self.H, self.D; m, v = D["mask"], A["v"]
        for name in ("in/hface_design.png", "out/hface_base.png"):
            I = load(name); n = len(I); l = I @ LUM; w = np.clip((I[..., 2] - I[..., 0] - .004) / .02, 0, 1) * np.clip((.62 - l) / .12, 0, 1)
            if "design" in name: w[int(n * (1 - self.uv[:, 1][self.f > .5].min())):] = 0          # clothes below the chin may be blue
            w = gf(w, n / 2048)[..., None]; save(I * (1 - w) + np.minimum(l, .16)[..., None] * np.array([1.06, .98, .92]) * w, name)
        nv = H["nv"].astype(float); chin = self.up(A["chin"])[2]; top = nv[:, 2].max(); H["htint"] = np.maximum(H["htint"], S((top - .022 - H["hv"][:, 2]) / .018) * np.clip(1 - m / .2, 0, 1)).astype(np.float32)
        # the neck ran out inside the jaw, below the edge of the head's skin: from there each of its directions now goes on to the inner side of the head
        z = nv.reshape(-1, 90, 3); za = z[..., 2].mean(0); order = np.argsort(za); up = [r for r in order if za[r] > chin - .005]; q = z[:, up[0]]; c = (q.max(0)[:2] + q.min(0)[:2]) / 2; n = len(z); ang = lambda p: np.arctan2(p[..., 1] - c[1], p[..., 0] - c[0]); rad = lambda p: np.hypot(p[..., 0] - c[0], p[..., 1] - c[1])
        def calm(R, more): return np.minimum(R, median_filter(np.r_[R[-15:], R, R[:15]], (31, 1))[15:-15] + more)          # single directions with a lock of hair or a fold must not make a lump
        lower = [r for r in order if chin - .045 < za[r] <= za[up[0]]]; W = z[:, lower]; t = ang(W); o = np.argsort(t[:, -1]); W[o, :, :2] = W[o, :, :2] - np.stack([np.cos(t[o]), np.sin(t[o])], -1) * (rad(W[o]) - calm(rad(W[o]), .0012))[..., None]; self.note["neck calmed mm"] = round(float(np.abs(W - z[:, lower]).max() * 1900), 1); z[:, lower] = W; q = z[:, up[0]]
        th, r0 = ang(q), rad(q); hv = self.up(v.astype(float)); hv = hv[(A["throat"] > .5) & (m < .2) & (hv[:, 2] > za[up[0]] - .004) & (hv[:, 2] < chin + .075)]; ha, hr, hz = ang(hv), rad(hv), hv[:, 2]; R = np.zeros((n, len(up)))
        for i in range(n):
            near = np.abs((ha - th[i] + np.pi) % (2 * np.pi) - np.pi) < .10; b = np.array([np.percentile(hr[near & (np.abs(hz - za[k]) < .003)], 10) if (near & (np.abs(hz - za[k]) < .003)).sum() > 3 else np.nan for k in up]); ok = np.flatnonzero(np.isfinite(b))
            if not len(ok): R[i] = rad(z[i, up]); continue          # only hair on this side: the neck as it was
            f = ok[0]; b = np.interp(np.arange(len(up)), ok, b[ok]); R[i] = np.minimum(b - .0022, r0[i] + .014); R[i, :f] = r0[i] + (R[i, f] - r0[i]) * S(np.arange(f) / max(f, 1))
        k = np.exp(-(np.arange(-6, 7) / 2.5) ** 2); k /= k.sum(); o = np.argsort(th); Q = calm(R[o], .0015)
        Q = np.minimum(np.stack([np.convolve(np.r_[Q[-6:, a], Q[:, a], Q[:6, a]], k, "valid") for a in range(len(up))], 1), Q + .0006); Q[:, 0] = r0[o]; R[o] = Q; R = np.clip(R, .012, None)
        for a, k in enumerate(up): z[:, k, 0], z[:, k, 1] = c[0] + np.cos(th) * R[:, a], c[1] + np.sin(th) * R[:, a]
        H["nv"] = z.reshape(-1, 3).astype(np.float32); show = np.isin(np.arange(90), up); H["na"] = np.where(np.tile(show, n), 1, H["na"]).astype(np.float32); self.note["neck profile"] = np.round(R[o][::8, ::6] * 1000).astype(int).tolist(); self.note["neck"] = [len(up), round(float(r0.mean()), 4), round(float(R[:, len(up) // 2].mean()), 4)]

    def cloth(self):
        """Colours of the cloth: for each of its colours the paint is compared with the picture where the picture shows it."""
        from scipy.cluster.vq import kmeans2
        H = self.H; n = len(H["bv"]); B, P = load("out/hfull_base.png"), load("in/hfull_design.png"); cb = np.zeros((n, 3)); cb[H["bf"].ravel()] = look_up(B, H["buv"].reshape(-1, 2)); cp = look_up(P, H["duvf"]); k = np.flatnonzero((H["bfront"] > .9) & (cb.sum(1) > 0)); np.random.seed(1); feel = lambda c: np.c_[c - (c @ LUM)[:, None], (c @ LUM) * .5]
        cen, lab = kmeans2(feel(cb[k]), 6, minit="++", seed=1); O, W = np.zeros_like(B), np.full(B.shape[:2], 1e-6); FB = np.concatenate([B - (B @ LUM)[..., None], (B @ LUM)[..., None] * .5], -1); told = []
        for j in range(6):
            q = k[lab == j]
            if len(q) < 400: continue
            a, b = np.median(cb[q], 0), np.median(cp[q], 0); g = np.clip(lin(b) / np.maximum(lin(a), 1e-4), .5, 5); w = np.exp(-(np.linalg.norm(FB - cen[j], axis=-1) / .05) ** 2); O += w[..., None] * g; W += w; told.append((rgb(a), rgb(b), len(q)))
        self.note["cloth"] = told; g = (O + .02) / (W + .02)[..., None]; save((lin(B) * g) ** (1 / 2.2), "out/hfull_base.png")

    def lining(self):
        """A piece of the under-dress just behind the front of the clothes, up to their edge."""
        H = self.H; v = H["bv"].astype(float); neck = dict(zip([str(x) for x in H["jnames"]], H["joints"]))["neck"]; X, Z = np.linspace(-.046, .046, 81) + neck[0], np.linspace(-.17, .05, 151) + neck[2]; Vs, Fs, cols = [], [], []; pic = load("in/hfull_design.png")
        def sheet(a, b, h, z, n, m, inner, off):          # h: distance of the cloth over a grid (n x m); its innermost values, smoothed, a little further in, up to 7 mm below the edge of the cloth
            Y, top = np.full((n, m), np.nan), np.full(n, -9.)
            for i, j, y, q in zip(a, b, h, z): Y[i, j] = y if np.isnan(Y[i, j]) else inner(Y[i, j], y); top[i] = max(top[i], q)
            return (None, None) if np.isfinite(Y).sum() < 300 else (gf(Y[tuple(edt(np.isnan(Y), return_distances=False, return_indices=True))], 2.) + off, gf(minimum_filter1d(np.maximum(top, Z[0]), 7), 1.5) - .007)
        def add(V, use, n, m, closed=False):
            o = sum(map(len, Vs)); Vs.append(V.reshape(-1, 3)); Fs.extend((o + i * m + j, o + (i + 1) % n * m + j, o + (i + 1) % n * m + j + 1, o + i * m + j + 1) for i in range(n if closed else n - 1) for j in range(m - 1) if use[i, j:j + 2].all() and use[(i + 1) % n, j:j + 2].all())
        jz = np.round((v[:, 2] - Z[0]) / (Z[1] - Z[0])).astype(int); zin = (jz >= 0) & (jz < 151); k = np.flatnonzero((v[:, 1] < neck[1] + .012) & (H["bfront"] > .35) & zin); a = np.round((v[k, 0] - X[0]) / (X[1] - X[0])).astype(int); ok = (a >= 0) & (a < 81); k, a = k[ok], a[ok]
        Y, edge = sheet(a, jz[k], v[k, 1], v[k, 2], 81, 151, max, .0024)
        if Y is not None: V = np.stack([np.repeat(X[:, None], 151, 1), Y, np.repeat(Z[None], 81, 0)], -1); add(V, V[..., 2] < edge[:, None], 81, 151); c = look_up(pic, H["duvf"][k]); cols.append(np.median(c[(np.abs(v[k, 2] - edge[a]) < .012) & (np.abs(a - 40) < 15)], 0))
        # round the neck
        nv = H["nv"]; r = nv[np.abs(nv[:, 2] - neck[2]) < .006]; c0 = (r.max(0)[:2] + r.min(0)[:2]) / 2 if len(r) else neck[:2]; d = v[:, :2] - c0; rad = np.hypot(*d.T); th = np.arctan2(d[:, 1], d[:, 0]); k = np.flatnonzero((rad < .085) & (v[:, 2] > neck[2] - .045) & zin); a = ((th[k] + np.pi) / (2 * np.pi) * 120).astype(int) % 120
        Y, edge = sheet(a, jz[k], rad[k], v[k, 2], 120, 151, min, -.0022)
        if Y is not None: T = (np.arange(120) + .5) / 120 * 2 * np.pi - np.pi; V = np.stack([c0[0] + np.cos(T)[:, None] * Y, c0[1] + np.sin(T)[:, None] * Y, np.repeat(Z[None], 120, 0)], -1); add(V, (V[..., 2] < edge[:, None] + .003) & (V[..., 2] > neck[2] - .045), 120, 151, True)
        if Fs and cols: np.savez("out/lining.npz", v=np.concatenate(Vs), f=np.array(Fs), colour=cols[0]); self.note["lining"] = [len(Fs), rgb(cols[0])]

    def run(self):
        self.tone(); self.brows(); self.head(); self.shade(); self.even(); self.neck()
        for f in ("out/lining.npz",): Path(f).unlink(missing_ok=True)
        if self.say.get("lining", True): self.lining()
        if self.say.get("cloth", True): self.cloth()
        for f, d in zip(KEEP[:3], (self.H, self.A, self.D)): np.savez(f, **d)
        Path("out/refined.json").write_text(json.dumps(self.note, ensure_ascii=False)); print("REFINED", json.dumps(self.note, ensure_ascii=False))


if __name__ == "__main__": Refine(sys.argv[1]).run()
