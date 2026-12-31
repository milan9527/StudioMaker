"""alive.py: what a living body does while it stands. python -I alive.py in.npz out.npz [seed]

in.npz: X (frames, parts, 3) origins and R (frames, parts, 3, 3) rotations of the parts in the room, names of the parts:
pelvis torso head arm_l fore_l hand_l arm_r fore_r hand_r leg_l shin_l foot_l leg_r shin_r foot_r; Z up, 24 pictures a second.
Breath, weight from leg to leg, the trunk follows the head late, shoulders and arms follow the trunk later. The feet stay where they are.
In quick movement (over .35 m/s) nothing is added: a recording has its own life."""
import sys, numpy as np
S5 = lambda x: (lambda c: c**3 * (c * (6 * c - 15) + 10))(np.clip(x, 0, 1))
un = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)

def rot(v):
    """rotation vectors (n,3) -> matrices"""
    v = np.atleast_2d(v); a = np.linalg.norm(v, axis=1)[:, None, None]; k = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-12); z = 0 * k[:, 0]
    K = np.stack([np.stack([z, -k[:, 2], k[:, 1]], 1), np.stack([k[:, 2], z, -k[:, 0]], 1), np.stack([-k[:, 1], k[:, 0], z], 1)], 1)
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K

def vec(R):
    c = np.clip((np.trace(R, axis1=1, axis2=2) - 1) / 2, -1, 1); a = np.arccos(c); s = np.where(np.sin(a) < 1e-6, 1, 2 * np.sin(a))
    return np.stack([R[:, 2, 1] - R[:, 1, 2], R[:, 0, 2] - R[:, 2, 0], R[:, 1, 0] - R[:, 0, 1]], 1) / s[:, None] * a[:, None]

def lag(x, hz, damp=.7):
    """follows as a spring does: late, a little too far, then rest"""
    v = np.zeros(x.shape[1]); p = x[0].copy(); o = []; w = 2 * np.pi * hz
    for q in x:
        for _ in range(8): v += (w * w * (q - p) - 2 * damp * w * v) / 192; p = p + v / 192
        o.append(p.copy())
    return np.array(o)

def smooth(x, n):
    k = np.hanning(2 * n + 3)[1:-1]; k /= k.sum(); return np.stack([np.convolve(np.pad(c, n, "edge"), k, "valid") for c in np.asarray(x, float).reshape(len(x), -1).T], 1).reshape(np.shape(x))

def leg(h, t, l1, l2, pole):
    d = t - h; D = np.clip(np.linalg.norm(d), abs(l1 - l2) + 1e-3, (l1 + l2) * .9995); u = un(d); c = np.clip((l1 * l1 + D * D - l2 * l2) / (2 * l1 * D), -1, 1); p = un(pole - u * (pole @ u))
    return h + u * l1 * c + p * l1 * np.sqrt(max(1 - c * c, 0))

def least(a, b):
    c = np.cross(a, b); n = np.linalg.norm(c); return rot(c / max(n, 1e-9) * np.arctan2(n, a @ b))[0]

def live(X0, R0, names, seed=0):
    X0, R0 = X0.astype(float), R0.astype(float); X, R = X0.copy(), R0.copy(); I = [str(n) for n in names].index; N = len(X); t = np.arange(N) / 24; r = np.random.default_rng(seed); P, T, H = I("pelvis"), I("torso"), I("head"); up = np.array([0, 0, 1.])
    wave = lambda f: (lambda a, b: .75 * np.sin(2 * np.pi * f * t + a) + .35 * np.sin(2 * np.pi * f * 2.37 * t + b))(*r.uniform(0, 6.28, 2))
    speed = smooth(np.linalg.norm(np.gradient(X0[:, T], axis=0), axis=1) * 24, 4); w = 1 - S5((speed - .10) / .35); ph = 2 * np.pi * t / 3.3 + r.uniform(0, 6.28); breath = np.sin(ph) + .22 * np.sin(2 * ph + .6)
    front = un(smooth(-R0[:, P, :, 1] * [1, 1, 0], 6)); left = np.cross(np.tile(up, (N, 1)), front); side = .011 * wave(.13) + .004 * wave(.31); fwd = .006 * wave(.17); yaw = np.radians(1.6 * wave(.12))
    dX = (left * side[:, None] + front * fwd[:, None] - up * (.0035 * np.abs(side / .011))[:, None]) * w[:, None]; X[:, P] += dX
    turn = vec(np.einsum("nba,nbc->nac", R0[:, T], R0[:, H])); follow = lag(turn, 1.1, .9) - turn.mean(0) * .4
    dT = rot((up * yaw[:, None] - left * np.radians(1.15 * breath)[:, None] + np.einsum("nab,nb->na", R0[:, T], follow * [.24, .18, .30])) * w[:, None]); R[:, T] = dT @ R0[:, T]; X[:, T] = X[:, P] + (X0[:, T] - X0[:, P]); arms = rot(lag(vec(dT), 1.6, .6))
    X[:, H] = X[:, T] + np.einsum("nab,nb->na", dT, X0[:, H] - X0[:, T]); R[:, H] = rot(vec(dT) * .18) @ R0[:, H]
    for s in "lr":
        a, f, h = (I(n + s) for n in ("arm_", "fore_", "hand_")); X[:, a] = X[:, T] + np.einsum("nab,nb->na", dT, X0[:, a] - X0[:, T]); at = a
        for part in (a, f, h):
            if part != a: X[:, part] = X[:, at] + np.einsum("nab,nb->na", arms, X0[:, part] - X0[:, at])
            R[:, part] = arms @ R0[:, part]; at = part
        l, k, e = (I(n + s) for n in ("leg_", "shin_", "foot_")); l1, l2 = np.linalg.norm(X0[0, k] - X0[0, l]), np.linalg.norm(X0[0, e] - X0[0, k]); X[:, l] = X0[:, l] + dX
        for i in range(N):
            knee = leg(X[i, l], X0[i, e], l1, l2, X0[i, k] - (X0[i, l] + X0[i, e]) / 2 + front[i] * .02); R[i, l] = least(un(X0[i, k] - X0[i, l]), un(knee - X[i, l])) @ R0[i, l]; R[i, k] = least(un(X0[i, e] - X0[i, k]), un(X0[i, e] - knee)) @ R0[i, k]; X[i, k] = knee
    return X, R

if __name__ == "__main__":
    z = dict(np.load(sys.argv[1])); X, R = live(z["X"], z["R"], z["names"], int(sys.argv[3]) if len(sys.argv) > 3 else 0); f = [str(n) for n in z["names"]].index
    print("moved, mm: pelvis", (np.abs(X - z["X"])[:, f("pelvis")].max() * 1000).round(1), "head", (np.abs(X - z["X"])[:, f("head")].max() * 1000).round(1), "feet", (np.abs(X - z["X"])[:, f("foot_l")].max() * 1000).round(3)); np.savez(sys.argv[2], **(z | {"X": X.astype(np.float32), "R": R.astype(np.float32)}))
