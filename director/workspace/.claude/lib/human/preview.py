"""preview.py FIGURE.npz PERSON_DIR CLIP.npz OUT.jpg [frames 0,10,20] : quick clay pictures, front and side, before anything is rendered"""
from core import *; from ras import raster; from PIL import Image
def pictures(X, D, clip, out, fr=None, W=165, H=300, ang=(-20, 75, 165)):
    z = np.load(X); p = Person(D); th = np.load(clip)["th"] if isinstance(clip, str) else clip; fr = fr or np.linspace(0, len(th) - 1, 6).astype(int).tolist(); G, _, P = p.mats(th[fr]); rows = [[] for _ in ang]; rg = np.random.default_rng(3); n = [i for i in range(len(z["names"])) if len(z[f"f{i}"])]; col = {i: np.array([.62, .58, .55]) + rg.uniform(-.22, .22, 3) for i in n}; top = z["v0"][:, 2].max() if 0 else max(z[f"v{i}"][:, 2].max() for i in n)
    for a in range(len(fr)):
        Vs, Fs, Cs, k = [], [], [], 0
        for i in n: V = p.skin(str(i), z[f"v{i}"].astype(float), G[a]); Vs.append(V); f_ = z[f"f{i}"].astype(np.int64); h_ = p.z[f"hide_{i}"] if f"hide_{i}" in p.z.files else None; f_ = f_ if h_ is None else f_[~np.isin(f_, h_).any(1)]; Fs.append(f_ + k); Cs.append(np.repeat(col[i][None], len(V), 0)); k += len(V)
        V, F_, Q = map(np.concatenate, (Vs, Fs, Cs)); c = np.array([P[a, 0, 0], P[a, 0, 1], top * .52]); s = H / (top * 1.13)
        for r, an in zip(rows, ang):
            an = math.radians(an); rr = np.array([math.cos(an), math.sin(an), 0]); f = np.array([-math.sin(an), math.cos(an), 0]); q = V - c; d, T, B = raster(np.c_[q @ rr * s + W / 2, H / 2 - q[:, 2] * s, q @ f], F_, W, H); m = T >= 0; t = F_[T[m]]; N = un(np.cross(V[t[:, 1]] - V[t[:, 0]], V[t[:, 2]] - V[t[:, 0]])); im = np.full((H, W, 3), .25); im[m] = Q[t[:, 0]] * (.35 + .8 * np.abs(N @ (-f * .7 + np.array([0, 0, .5]) + rr * .4)))[:, None]; r.append((np.clip(im, 0, 1) ** .6 * 255).astype(np.uint8))
    Image.fromarray(np.concatenate([np.concatenate(r, 1) for r in rows], 0)).save(out, quality=88)
if __name__ == "__main__": pictures(*sys.argv[1:5], [int(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else None)
