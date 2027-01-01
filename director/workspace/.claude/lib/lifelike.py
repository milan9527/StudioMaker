"""A person who looks filmed, not modelled: the form and the skin come from a photo-real portrait, never from hand-set bumps. numpy and scipy; look() also trimesh, mediapipe and numba or a GPU machine.

  PORTRAIT                                   words for the picture model: one person, straight to the camera, hair up, plain blue ground
  scan = look("x.glb", "scan.npz")           front picture, depth, landmarks and points of the sculpture made from that portrait (skill sculpture)
  V2, info = wrap(V, Q, tri, bary, scan)     your own head topology (with lids, lips, expressions) laid on the sculpture; ears, skull and neck follow softly
  skin = unlight(photo, seen, keep)          light out of the portrait, pores and colour stay; even_sides() makes both halves of a face equally bright
  resize_hand(v, w, joints, tips, mm)        palm and fingers with the bone lengths of a real hand
  gaze_limit(lower_lid, ball, r, iris)       highest gaze (degrees) at which no white shows under the iris
Everything in millimetres: x to the person's left, y to the back, z up. Quads Q (n,4)."""
import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import RBFInterpolator
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

PORTRAIT = ("真人摄影肖像，超写实，八十五毫米镜头，真实皮肤毛孔、细小绒毛、肤色自然不均，没有磨皮。正面头像，完全正对镜头，平视，表情平静，嘴唇自然闭合，光线柔和均匀，没有强烈阴影，纯色亮蓝色背景。{who}，"
            "五官立体，骨相清晰：眉骨与眼窝有明显起伏，颧骨、鼻梁、鼻翼、人中、唇峰、下颌线都清楚。头发全部光滑地向后梳起，没有刘海，没有碎发，两只耳朵完全露出，没有耳环，没有头饰。脖子修长，露出颈根，穿纯白色交领里衣。发顶到锁骨完整入画。")
WOMAN_HAND = [[31, 31, 26.5], [37, 22.5, 21.5], [41, 26.5, 22.5], [38, 25, 22], [29.5, 17.5, 19]]          # thumb to little finger, three parts each, for a hand of 175 mm
CONTOUR = {10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109}
smooth = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def look(glb, out=None, height=900, turn=True):
    """Front view of a sculpture (z up after loading): points, normals, colours and the 478 landmarks of MediaPipe in space. turn: Pixal3D faces backwards."""
    import mediapipe as mp, trimesh, urllib.request, os
    from mediapipe.tasks.python import vision, BaseOptions
    m = trimesh.load(glb, process=False, force="mesh"); s = -1 if turn else 1; flip = lambda a: np.stack([s * a[:, 0], -s * a[:, 2], a[:, 1]], 1)
    v, n, f, uv = flip(np.asarray(m.vertices, float)), flip(np.asarray(m.vertex_normals, float)), np.asarray(m.faces), np.asarray(m.visual.uv, float); t = np.asarray(m.visual.material.baseColorTexture.convert("RGB"))
    colour = t[np.clip(((1 - uv[:, 1]) * t.shape[0]).astype(int), 0, t.shape[0] - 1), np.clip((uv[:, 0] * t.shape[1]).astype(int), 0, t.shape[1] - 1)]
    k = height / (np.ptp(v[:, 2]) * 1.08); mid = v[:, 2].min() / 2 + v[:, 2].max() / 2; w = height; depth, image = np.full((height, w), np.inf), np.zeros((height, w, 3), np.uint8) + 60
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]; p = np.concatenate([v, (a + b + c) / 3, (a + b) / 2, (b + c) / 2, (a + c) / 2]); q = np.concatenate([colour] + [(colour[f[:, i]].astype(int) + colour[f[:, j]]) // 2 for i, j in ((0, 1), (0, 1), (1, 2), (0, 2))])
    x, y = np.round(p[:, 0] * k + w / 2).astype(int), np.round(height / 2 - (p[:, 2] - mid) * k).astype(int); fn = np.cross(b - a, c - a); fn *= np.sign((fn * n[f[:, 0]]).sum(1))[:, None]; towards = np.concatenate([n[:, 1]] + [fn[:, 1]] * 4) < 0          # only what faces the camera
    x, y, p, q = [np.concatenate([g[towards] + d for d in ((-1, 0, 1) * 3 if g is x else (-1, -1, -1, 0, 0, 0, 1, 1, 1))]) if g is x or g is y else np.concatenate([g[towards]] * 9) for g in (x, y, p, q)]; ok = (x >= 0) & (x < w) & (y >= 0) & (y < height); o = np.argsort(-p[ok, 1]); depth[y[ok][o], x[ok][o]] = p[ok, 1][o]; image[y[ok][o], x[ok][o]] = q[ok][o]
    hole = ~np.isfinite(depth) | (depth > nd.minimum_filter(depth, 5) + .03 * np.ptp(v[:, 1])); near = nd.distance_transform_edt(hole, return_distances=True, return_indices=True); fill = hole & (near[0] < 4); i = near[1][:, fill]; image[fill] = image[i[0], i[1]]; depth[fill] = depth[i[0], i[1]]
    task = "/tmp/face_landmarker.task"
    if not os.path.exists(task): urllib.request.urlretrieve("https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task", task)
    r = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=task))).detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=image)); assert r.face_landmarks, "no face seen from the front: try turn=False"
    px, py = (np.array([[q.x * w, q.y * height] for q in r.face_landmarks[0]]).T).clip(0, height - 1); d = np.where(np.isfinite(depth), depth, np.nan); dz = np.array([np.nanmedian(d[max(int(b) - 2, 0):int(b) + 3, max(int(a) - 2, 0):int(a) + 3]) for a, b in zip(px, py)])
    scan = dict(v=v, n=n, c=colour, L=np.c_[(px - w / 2) / k, dz, (height / 2 - py) / k + mid])
    if out: np.savez(out, **scan)
    return scan | dict(image=image)


def _fit(a, b, w):
    w = w / w.sum(); ma, mb = (a * w[:, None]).sum(0), (b * w[:, None]).sum(0); u, s, vt = np.linalg.svd(((b - mb) * w[:, None]).T @ (a - ma)); d = np.diag([1, 1, np.sign(np.linalg.det(u @ vt))]); r = u @ d @ vt; k = (s * np.diag(d)).sum() / ((a - ma) ** 2 * w[:, None]).sum(); return k, r, mb - k * r @ ma


def wrap(V, Q, tri, bary, scan, hold=None, eyes_mm=63., dark=.26, symmetric=.8):
    """V (n,3) a head with good topology, roughly of human size; tri, bary (468,3): where the landmarks of MediaPipe lie on it, tri < 0 = unknown. hold (n,) True: linings of mouth, nose, sockets and ears,
    which only follow. Returns the new points and {landmarks, balls}: where the portrait has its features, in the same millimetres."""
    V = np.asarray(V, float).copy(); n = len(V); hold = np.zeros(n, bool) if hold is None else np.asarray(hold, bool)
    e = np.unique(np.sort(np.concatenate([Q[:, [k, (k + 1) % 4]] for k in range(4)]), 1), axis=0); W = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr(); deg = np.maximum(np.asarray(W.sum(1)).ravel(), 1); lap = diags(1 / deg) @ W - diags(np.ones(n)); bi = lap @ lap
    good = (tri >= 0).all(1) & np.isfinite(scan["L"][:len(tri)]).all(1); good &= ~np.isin(np.arange(len(tri)), list(CONTOUR)); own = (V[np.maximum(tri, 0)] * bary[..., None]).sum(1); seen = np.nan_to_num(scan["L"][:len(tri)]); w = good * 1.
    for _ in range(6): k, r, t = _fit(seen, own, w + 1e-9); w = good / (1 + (np.linalg.norm(k * seen @ r.T + t - own, axis=1) / 4) ** 2)
    S, N, L = k * scan["v"] @ r.T + t, scan["n"] @ r.T, k * seen @ r.T + t; left, right = L[[362, 263]].mean(0), L[[33, 133]].mean(0); mid = (left + right) / 2; g = eyes_mm / np.linalg.norm(left - right); shift = -np.array([mid[0], 0, 0]); S, L = mid + (S - mid) * g + shift, mid + (L - mid) * g + shift
    # 1 the features go to their places
    near = good & (np.linalg.norm(L - own, axis=1) < 22); a = np.linspace(0, 2 * np.pi, 40, endpoint=False); z0 = L[:, 2].mean(); ring = np.c_[105 * np.cos(a), 0 * a, z0 + 20 + 128 * np.sin(a)]
    field = RBFInterpolator(np.r_[own[near], ring][:, [0, 2]], np.r_[(L - own)[near], 0 * ring], kernel="thin_plate_spline", smoothing=4.); start = V.copy(); V = V + field(V[:, [0, 2]]) * smooth((48 - V[:, 1]) / 60)[:, None]
    # 2 the surface goes to the sculpture, first stiff, then soft; eyes, the line of the mouth and hair are left out
    T = np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])
    def normals(P): f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); return unit(np.stack([np.bincount(T.ravel(), np.repeat(f[:, c], 3), n) for c in range(3)], 1))
    out = -np.sign(normals(V)[(np.abs(V[:, 0]) < 20) & (V[:, 1] < np.percentile(V[:, 1], 12))][:, 1].mean()); ez = (L[33, 2] + L[263, 2] + L[133, 2] + L[362, 2]) / 4; lum = scan["c"] @ [.3, .59, .11] / 255; skin = ~((lum < dark) & ((S[:, 2] > ez + 27) | (np.abs(S[:, 0]) > 56))); tree, P, PN = cKDTree(S[skin]), S[skin], N[skin]
    x, y, z = V.T; zone = smooth((40 - y) / 26) * smooth((z - ez + 158) / 26) * ~hold * (1 - smooth((z - ez - 18 - .3 * (50 - np.abs(x))) / 16)) * (1 - smooth((np.abs(x) - 44) / 10) * smooth((z - ez - 1) / 12)) * ~((np.abs(x) > 50) & (np.hypot((y - 31) / 24, (z - ez + 14) / 34) < 1.1))
    lids = np.min([np.hypot((x - c[0]) / 21, (z - c[2]) / 12.5) for c in ((L[33] + L[133]) / 2, (L[362] + L[263]) / 2)], 0); free = smooth((lids - .72) / .45) * smooth((np.hypot((x - L[13, 0]) / 30, (z - L[13, 2]) / 3.2) - .35) / .9)
    for stiff, far in ((60, 14), (18, 10), (5, 8), (1.6, 6), (.55, 5), (.28, 4)):
        nn = normals(V) * out; d, i = tree.query(V, k=6); m = (np.einsum("nij,nj->ni", PN[i], nn) > .55) & (d < far); q = m / (d + .25) ** 2; s = q.sum(1); goal = (P[i] * q[..., None]).sum(1) / np.maximum(s, 1e-9)[:, None]; wt = (s > 0) * zone * free; step = (goal - V) * (s > 0)[:, None]; step = .9 * nn * (step * nn).sum(1)[:, None] + .1 * step
        lu = splu((bi.T @ bi * stiff * 20 + diags(wt + np.where(zone < .01, 2., 1e-4))).tocsc()); V = V + np.stack([lu.solve(wt * step[:, c]) for c in range(3)], 1)
    # 3 both sides nearly alike, then ears, skull and neck follow the face like a soft skin
    mir = cKDTree(start).query(start * [-1, 1, 1])[1]; both = np.minimum(zone, zone[mir]); V = V + .5 * symmetric * (V[mir] * [-1, 1, 1] - V) * smooth(both / .3)[:, None]; move = V - start; keep = smooth((both - .55) / .35) * ~hold; fixed = .6 * ((start[:, 1] > 62) | (start[:, 2] < ez - 166) | (start[:, 2] > ez + 96))
    lu = splu((bi.T @ bi * 40 + lap.T @ lap * .02 + diags(keep + fixed + 1e-6)).tocsc()); V = start + np.stack([lu.solve(keep * move[:, c]) for c in range(3)], 1)
    lower = np.mean([L[i, 2] for i in (144, 145, 373, 374)]); wide = (np.abs(L[33, 0]) + np.abs(L[263, 0]) + np.abs(L[133, 0]) + np.abs(L[362, 0])) / 4; return V, dict(landmarks=L, balls=np.array([[s * (wide + 1.7), np.nan, lower + 6.5] for s in (1, -1)]))


def unlight(photo, seen, keep=None, width=11., per_mm=4., much=.86):
    """photo (h,w,3) linear 0-1; seen: weight of good skin (no hair, brows, eyes, lips); takes out light wider than `width` mm."""
    s = width * per_mm; w = np.maximum(nd.gaussian_filter(seen.astype(np.float32), s), 1e-3); low = np.stack([nd.gaussian_filter(photo[..., c] * seen, s) / w for c in range(3)], -1); tone = np.median(photo[seen > .5], 0); flat = np.clip(photo * (tone / np.clip(low, .05, None)) ** much, 0, 1)
    return flat if keep is None else flat * (1 - keep[..., None]) + photo * keep[..., None]


def even_sides(front, seen, soft=6.):
    """front: picture of a face on a grid whose middle column is the middle of the face: low light becomes the same left and right, details stay."""
    w = nd.gaussian_filter(seen.astype(np.float32), soft) + 1e-3; low = np.stack([nd.gaussian_filter(front[..., c] * seen, soft) / w for c in range(3)], -1); return front * np.clip((low + low[:, ::-1]) / 2 / np.maximum(low, .05), .7, 1.4)


def resize_hand(v, w, joints, tips, mm=WOMAN_HAND, palm=1., thick=1.09):
    """v points, w (n,16) weights: wrist, then three per finger from the thumb; joints (16,3), tips (5,3) in the same unit; mm: lengths of the parts in that unit. Thickness stays or grows a little."""
    J, T = np.asarray(joints, float), np.asarray(tips, float); J2, T2 = J.copy(), T.copy(); d0 = unit(J[7] - J[0]); S = [np.eye(3) + (palm - 1) * np.outer(d0, d0)] + [None] * 15
    for i in range(5):
        k = 1 + 3 * i; J2[k] = J2[0] + S[0] @ (J[k] - J[0]); ends = [J[k], J[k + 1], J[k + 2], T[i]]
        for s in range(3):
            d = ends[s + 1] - ends[s]; u = unit(d); S[k + s] = thick * (np.eye(3) - np.outer(u, u)) + mm[i][s] / np.linalg.norm(d) * np.outer(u, u); end = J2[k + s] + u * mm[i][s]
            if s < 2: J2[k + s + 1] = end
            else: T2[i] = end
    w = w / np.maximum(w.sum(1, keepdims=True), 1e-9); return sum(((v - J[b]) @ S[b].T + J2[b]) * w[:, b:b + 1] for b in range(16)), J2, T2


def gaze_limit(lower_lid, ball, r=18.3, iris=6.75, cover=.35):
    """Heights in mm: pitch of the eye above which white would show between iris and lower lid. Ask every frame, after the expression has moved the lid."""
    return float(np.degrees(np.arcsin(np.clip((lower_lid + iris - cover - ball) / r, -.9, .9))))
