import numpy as np
def _grid(H, UF=1.):
    from scipy.ndimage import gaussian_filter, distance_transform_edt
    v = H["bv"].astype(float); J = dict(zip([str(x) for x in H["jnames"]], H["joints"])); n = J["neck"]; X = np.linspace(-.046, .046, 81) + n[0]; Z = np.linspace(-.17, .012, 122) + n[2]; Y = np.full((81, 122), np.nan); top = np.full(81, -9.)
    k = (v[:, 1] < n[1] + .012) & (H["bfront"] > .35); ix = np.round((v[k, 0] - X[0]) / (X[1] - X[0])).astype(int); iz = np.round((v[k, 2] - Z[0]) / (Z[1] - Z[0])).astype(int); ok = (ix >= 0) & (ix < 81) & (iz >= 0) & (iz < 122)
    for a, b, y, z in zip(ix[ok], iz[ok], v[k, 1][ok], v[k, 2][ok]): Y[a, b] = y if np.isnan(Y[a, b]) else max(Y[a, b], y); top[a] = max(top[a], z)
    i = distance_transform_edt(np.isnan(Y), return_distances=False, return_indices=True); Y = gaussian_filter(Y[tuple(i)], 2.0) + .0024
    from scipy.ndimage import minimum_filter1d; top = gaussian_filter(minimum_filter1d(np.maximum(top, Z[0]), 7), 1.5) - .007
    V = np.stack([np.repeat(X[:, None], 122, 1), Y, np.repeat(Z[None], 81, 0)], -1); use = V[..., 2] < top[:, None]; F = [(a * 122 + b, (a + 1) * 122 + b, (a + 1) * 122 + b + 1, a * 122 + b + 1) for a in range(80) for b in range(121) if use[a:a + 2, b:b + 2].all()]
    return V.reshape(-1, 3) * UF, F

H=dict(np.load("real/people/suniang/out/hero.npz")); V,F=_grid(H); np.savez("work/lining.npz",v=V,f=np.array(F)); print("lining",V.shape,len(F))
