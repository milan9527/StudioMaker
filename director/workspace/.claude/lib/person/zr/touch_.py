"""touch_.py : hands that touch and do not sink in. Closer(side, th, G, target points, target normals): the palm is moved until it only just touches, then every finger bends until it meets the thing it holds"""
from move import *; from scipy.spatial import cKDTree
hd=np.load("/home/ec2-user/lab/zb/d/hands.npz"); F_=hd["f"]; FI=("index","middle","ring","pinky","thumb")
def normals(V,F,out=0): e=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); N=np.stack([np.bincount(F.ravel(),np.repeat(e[:,c],3),len(V)) for c in range(3)],1); N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12; return N*np.sign(N[V[:,out].argmax(),out])
def handpts(s,G,step=1):
    S="L" if s=="l_" else "R"; return skin("hand"+S,hd[S+"_v"].astype(float),G)
class Closer:
    def __init__(c,s,th,TV,TN,wr=None):
        c.s=s; c.th=th.copy(); c.kd=cKDTree(TV); c.TV,c.TN=TV,TN; S="L" if s=="l_" else "R"; w,i=g_["w_hand"+S],g_["i_hand"+S]; d=np.take_along_axis(i,w.argmax(1)[:,None],1)[:,0]; nz=np.flatnonzero(hd[S+"_k"]); c.part={f:nz[np.isin(d[nz],[K[s+f+j] for j in "123"])][::29] for f in FI}; c.palm=nz[np.isin(d[nz],[K[s+"wrist"],K[s+"thumb0"],K[s+"pinky0"]])][::37]; c.V=hd[S+"_v"].astype(float); c.w,c.i=w,i; c.fix=None if wr is None else wr
    def at(c,th,ix):
        G,_,P=mats(T_(th[None])); k=c.i[ix]; Q=np.einsum("nk,nkij->nij",c.w[ix],G[0][k]); X=np.einsum("nij,nj->ni",Q[:,:,:3],c.V[ix])+Q[:,:,3]
        return X
    def depth(c,X,pc=1.):
        d,j=c.kd.query(X,distance_upper_bound=.035); ok=np.isfinite(d)
        if ok.sum()<5: return 99.
        return float(np.percentile(np.einsum("ij,ij->i",X[ok]-c.TV[j[ok]],c.TN[j[ok]]),pc)*1000)
    def slide(c,n,lo=-.03,hi=.05,want=-1.2,parts=True):
        """how far the hand must go along n (away from the thing) so that the palm only touches"""
        ix=c.palm if not parts else np.concatenate([c.palm]+[c.part[f][::2] for f in FI[:4]]); X=c.at(c.th,ix)
        for _ in range(12):
            m=(lo+hi)/2
            if c.depth(X+n*m)<want: lo=m
            else: hi=m
        return hi
    def bend(c,f,names,lo,hi,want=-1.,shift=0.):
        """from open (lo) to closed (hi): as far as the finger goes before it sinks in"""
        a,b=0.,1.; I=[PN.index(c.s+f+n) for n in names]; lo,hi=np.array(lo,float),np.array(hi,float)
        for _ in range(9):
            m=(a+b)/2; t=c.th.copy(); t[I]=lo+(hi-lo)*m
            if c.depth(c.at(t,c.part[f])+shift,2.)<want: b=m
            else: a=m
        c.th[I]=lo+(hi-lo)*a; return a
