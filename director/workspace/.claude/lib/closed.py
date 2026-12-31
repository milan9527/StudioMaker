"""closed.py: one clean closed surface out of a mesh made from a picture. python closed.py in.npz|in.obj out.npz [cell]

Such meshes have hair-fine gaps, double walls and faces turned the wrong way: black lines at every edge when the camera comes near.
Here the inside is filled and the surface taken anew. in.npz: v (n,3), f (m,3). cell: size of the grid, default 1/480 of the longest side.
out.npz: v, f, near (index of the nearest old point: take colours and masks from there), cav (0..1, how deep a point lies: dirt goes there).
The base (lowest z) may be open. About a minute and 6 GB for 480 cells; needs scipy."""
import sys, numpy as np
from scipy import ndimage as nd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

def nets(L,iso):          # surface nets: one point per cell the surface goes through, one square per edge it crosses
    I=L>iso; S=np.array(L.shape)-1; c=np.zeros(S,np.uint8)
    for a in(0,1):
        for b in(0,1):
            for d in(0,1): c+=I[a:a+S[0],b:b+S[1],d:d+S[2]]
    x,y,z=np.nonzero((c>0)&(c<8)); idx=np.full(S,-1,np.int32); idx[x,y,z]=np.arange(len(x)); p=np.zeros((len(x),3)); k=np.zeros(len(x))
    for ax in range(3):
        o=[i for i in range(3) if i!=ax]
        for a in(0,1):
            for b in(0,1):
                q=[x.copy(),y.copy(),z.copy()]; q[o[0]]+=a; q[o[1]]+=b; A=L[tuple(q)]; q[ax]+=1; B=L[tuple(q)]; m=(A>iso)!=(B>iso); t=(iso-A[m])/(B[m]-A[m]); e=np.zeros((m.sum(),3)); e[:,ax]=t; e[:,o[0]]=a; e[:,o[1]]=b; p[m]+=e; k[m]+=1
    p=p/k[:,None]+np.stack([x,y,z],1); Q=[]
    for ax in range(3):
        u,v=(ax+1)%3,(ax+2)%3; sl=[slice(None)]*3; s2=[slice(None)]*3; sl[ax]=slice(0,-1); s2[ax]=slice(1,None); A,B=I[tuple(sl)],I[tuple(s2)]; e=np.stack(np.nonzero(A!=B),1); e=e[(e[:,u]>0)&(e[:,v]>0)&(e[:,u]<S[u])&(e[:,v]<S[v])]; f=A[tuple(e.T)]; c4=[]
        for a,b in((1,1),(0,1),(0,0),(1,0)): q=e.copy(); q[:,u]-=a; q[:,v]-=b; c4.append(idx[tuple(q.T)])
        c4=np.stack(c4,1); c4[~f]=c4[~f][:,::-1]; Q.append(c4)
    Q=np.concatenate(Q); return p,np.concatenate([Q[:,[0,1,2]],Q[:,[0,2,3]]])

def closed(W, f, H=None):
    W = np.asarray(W, np.float32); f = np.asarray(f, np.int64); H = H or float(np.ptp(W, axis=0).max()) / 480; pts = [W]
    for a, b in ((1/3, 1/3), (.5, 0), (0, .5), (.5, .5)): pts.append(W[f[:, 0]] * (1 - a - b) + W[f[:, 1]] * a + W[f[:, 2]] * b)          # large faces get points too
    big = np.linalg.norm(W[f[:, 1]] - W[f[:, 0]], axis=1).max() / H
    if big > 3:
        n = int(min(np.ceil(big), 24)); far = np.linalg.norm(W[f[:, 1]] - W[f[:, 0]], axis=1) + np.linalg.norm(W[f[:, 2]] - W[f[:, 0]], axis=1) > 2 * H; q = f[far]
        for i in range(n + 1):
            for j in range(n + 1 - i): pts.append(W[q[:, 0]] * (1 - (i + j) / n) + W[q[:, 1]] * (i / n) + W[q[:, 2]] * (j / n))
    P = np.concatenate(pts); lo = W.min(0) - 9 * H; S = np.ceil((W.max(0) - lo) / H).astype(int) + 10; g = ((P - lo) / H).astype(np.int32); occ = np.zeros(S, bool); occ[g[:, 0], g[:, 1], g[:, 2]] = True; del g, P, pts
    occ[:, :, :9] = occ[:, :, 9:10]; base = occ.copy(); base[:, :, :3] = nd.binary_fill_holes(nd.binary_dilation(occ[:, :, 9], iterations=6))[:, :, None]; K = 6.
    free = nd.distance_transform_edt(~base) > K; lab, _ = nd.label(free); outside = lab == lab[-1, -1, -1]; full = (nd.distance_transform_edt(~outside) > K + 1.0) | occ; full[:, :, :8] = False          # inside: where a ball of 6 cells cannot come from outside
    v, F = nets(nd.gaussian_filter(full.astype(np.float32), .62), .5); v = v * H + lo + H * .5
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); A = coo_matrix((np.ones(len(e) * 2, np.float32), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(v),) * 2).tocsr(); A.data[:] = 1
    _, l = connected_components(A); sz = np.bincount(l); k = sz[l] > sz.max() * .004; m = np.cumsum(k) - 1; F = m[F[k[F].all(1)]]; v = v[k]; A = A[k][:, k]; dg = np.asarray(A.sum(1)).ravel()[:, None]; v = .8 * v + .2 * (A @ v) / dg
    a, b, c = v[F[:, 0]], v[F[:, 1]], v[F[:, 2]]; fn = np.cross(b - a, c - a)
    if (a * fn).sum() < 0: F = F[:, ::-1]; fn = -fn
    N = np.zeros_like(v); [np.add.at(N, F[:, i], fn) for i in range(3)]; N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12; B = v.copy()
    for _ in range(14): B = .4 * B + .6 * (A @ B) / dg
    cav = ((B - v) * N).sum(1); return v.astype(np.float32), F.astype(np.int32), np.clip(cav / max(np.percentile(np.abs(cav), 95), 1e-9), 0, 1).astype(np.float32)

def load(p):
    if p.endswith(".npz"): z = np.load(p); return z["v"], z["f"]
    v, f = [], []
    for x in open(p):
        if x.startswith("v "): v.append([float(q) for q in x.split()[1:4]])
        elif x.startswith("f "): q = [int(t.split("/")[0]) - 1 for t in x.split()[1:]]; f += [(q[0], q[i], q[i + 1]) for i in range(1, len(q) - 1)]
    return np.array(v), np.array(f)

if __name__ == "__main__":
    W, f = load(sys.argv[1]); v, F, cav = closed(W, f, float(sys.argv[3]) if len(sys.argv) > 3 else None); near = cKDTree(W).query(v, workers=-1)[1].astype(np.int32); np.savez(sys.argv[2], v=v, f=F, cav=cav, near=near)
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); _, n = np.unique(e[:, 0].astype(np.int64) * len(v) + e[:, 1], return_counts=True); print("points", len(v), "faces", len(F), "open edges", int((n == 1).sum()))
