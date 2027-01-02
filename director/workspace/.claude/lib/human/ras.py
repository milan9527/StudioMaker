import numpy as np
from numba import njit
@njit(cache=True)
def raster(P,F,W,H):
    """P: x,y in pixels and depth (smaller = nearer). Returns depth, face index and barycentric coordinates per pixel."""
    D=np.full((H,W),1e9); I=np.full((H,W),-1); B=np.zeros((H,W,3))
    for f in range(len(F)):
        a,b,c=P[F[f,0]],P[F[f,1]],P[F[f,2]]; A=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
        if abs(A)<1e-12: continue
        x0,x1=max(0,int(np.floor(min(a[0],b[0],c[0])))),min(W-1,int(np.ceil(max(a[0],b[0],c[0])))); y0,y1=max(0,int(np.floor(min(a[1],b[1],c[1])))),min(H-1,int(np.ceil(max(a[1],b[1],c[1]))))
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):
                w1=((x-a[0])*(c[1]-a[1])-(c[0]-a[0])*(y-a[1]))/A; w2=((b[0]-a[0])*(y-a[1])-(x-a[0])*(b[1]-a[1]))/A; w0=1-w1-w2
                if w0>=-1e-6 and w1>=-1e-6 and w2>=-1e-6:
                    d=w0*a[2]+w1*b[2]+w2*c[2]
                    if d<D[y,x]: D[y,x]=d; I[y,x]=f; B[y,x,0]=w0; B[y,x,1]=w1; B[y,x,2]=w2
    return D,I,B
def tris(Q,*more):
    """Quads (with -1) to triangles; more: arrays per quad or per corner that go along."""
    t=Q[:,3]>=0; r=[np.concatenate([Q[:,:3],Q[t][:,[0,2,3]]])]
    for m in more: r.append(np.concatenate([m[:,:3],m[t][:,[0,2,3]]]) if m.ndim==2 else np.concatenate([m,m[t]]))
    return r
