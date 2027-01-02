"""wear.py : what he wears, moved by the bones (numpy only, also in Blender). W=Wear(dir); W.pose(G) ; W.at(name,V) ; the skirt of plates hangs from the belt and is pushed out by the legs"""
import numpy as np; from scipy.ndimage import gaussian_filter1d as gf1,maximum_filter1d as mx1
Z0=1.03; YC=-.045; NB=72; un=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
class Wear:
    def __init__(s,rig="rig.npz",d="d/"):
        s.g=np.load(rig,allow_pickle=True); s.keep=[str(x) for x in s.g["keep"]]; s.K={n:i for i,n in enumerate(s.keep)}; s.P=s.g["P"]; A=np.load(d+"arm.npz"); s.pc={}; s.V={k:A[k+"_v"].astype(float) for k in("iron","cord","rivet","leather","brass")}
        for k in("iron","rivet","brass","leather","cord"):
            V=s.V[k]; p=s.g["cp_"+k] if k in("iron","rivet","brass") else np.arange(len(V)); u,i=np.unique(p,return_inverse=True); c=np.stack([np.bincount(i,V[:,a])/np.bincount(i) for a in range(3)],1)[i]; s.pc[k]=(np.arctan2(c[:,1]-YC,c[:,0]),c[:,2]<Z0-.004)
        V=s.V["iron"]; q=s.pc["iron"][1]&(s.g["i_iron"][:,0]!=-1)&(np.abs(V[:,0])<.5); b=s.bin(np.arctan2(V[:,1]-YC,V[:,0])); r=np.hypot(V[:,0],V[:,1]-YC); hand=np.zeros(len(V),bool)
        for a in(0,): far=np.isin(s.g["i_iron"][:,0],[s.K[n] for n in s.keep if "arm" in n or "wrist" in n]); q&=~far
        s.zb=np.linspace(.50,1.0,11); s.rs=np.full((NB,11),np.nan)
        for j,z in enumerate(s.zb): m=q&(np.abs(V[:,2]-z)<.03); o=np.full(NB,9.); np.minimum.at(o,b[m],r[m]); s.rs[:,j]=np.where(o<8,o,np.nan)
        for j in range(11): x=s.rs[:,j]; k=np.isfinite(x); s.rs[:,j]=np.interp(np.arange(NB),np.flatnonzero(k),x[k],period=NB) if k.any() else s.rs[:,j-1]
        s.r0=gf1(s.rs[:,-1],2,mode="wrap"); s.arm_skirt={k:s.pc[k][1]&~np.isin(s.g["i_"+k][:,0],[s.K[n] for n in s.keep if "arm" in n or "wrist" in n]) for k in s.pc}
        B=s.g["BV"].astype(float); dom=np.take_along_axis(s.g["i_body"],s.g["w_body"].argmax(1)[:,None],1)[:,0]; s.leg=np.flatnonzero(np.isin(dom,[s.K[a+b_] for a in("l_","r_") for b_ in("upleg","lowleg")]))[::3]; s.B=B; s.th=None
    bin=staticmethod(lambda a:((a/(2*np.pi)%1)*NB).astype(int)%NB)
    def skin(s,k,V,G,ix=slice(None)): w,i=s.g["w_"+k][ix],s.g["i_"+k][ix]; Q=np.einsum("nk,nkij->nij",w,G[i]); return np.einsum("nij,nj->ni",Q[:,:,:3],V)+Q[:,:,3]
    def need(s,G,cl=.022):
        """how far the legs push the skirt out, per direction (radians)"""
        R=G[0]; X=s.skin("body",s.B[s.leg],G,s.leg); X=(X-R[:,3])@R[:,:3]; X=X[(X[:,2]<.86)&(X[:,2]>.50)]; r=np.hypot(X[:,0],X[:,1]-YC)+cl; b=s.bin(np.arctan2(X[:,1]-YC,X[:,0])); j=np.clip(np.round((X[:,2]-.50)/.05).astype(int),0,10); o=np.full(NB,-.45); np.maximum.at(o,b,(r-s.rs[b,j])/np.maximum(Z0-X[:,2],.06)); return np.arctan(o)
    def flaps(s,Gs,fps=24.):
        I4=np.tile(np.c_[np.eye(3),np.zeros(3)],(len(s.keep),1,1)); n0=mx1(s.need(I4),5,mode="wrap"); print("needs at rest, degrees",np.degrees(n0).max().round(1)); ph=(np.arange(NB)+.5)/NB*2*np.pi; E_=np.stack([np.cos(ph),np.sin(ph)],1); gl=-np.stack([G[0][2,:3] for G in Gs]); hang=np.arctan2(gl[:,:2]@E_.T,-gl[:,2:3]); a=np.stack([s.need(G,.027)-n0 for G in Gs]); a=gf1(mx1(a,3,axis=1,mode="wrap"),1.5,axis=1,mode="wrap"); a=gf1(mx1(a,3,axis=0,mode="nearest"),1.4,axis=0,mode="nearest"); hang=gf1(hang,2.5,axis=0,mode="nearest"); s.th=np.clip(gf1(np.maximum(a,hang),1.,axis=1,mode="wrap"),-.5,1.); return s.th
    def tilt(s,V,ph,on,th):
        """turn outwards about the belt"""
        b=ph/(2*np.pi)%1*NB-.5; a=np.interp(b,np.arange(-1,NB+1),np.r_[th[-1],th,th[0]]); h0=np.interp(b,np.arange(-1,NB+1),np.r_[s.r0[-1],s.r0,s.r0[0]]); e=np.stack([np.cos(ph),np.sin(ph)],1); o=V.copy(); q=V[:,:2]-[0,YC]; rho=(q*e).sum(1)-h0; h=V[:,2]-Z0; c,sn=np.cos(a),np.sin(a); r2=rho*c-h*sn; h2=rho*sn+h*c; o[:,:2]+=e*(r2-rho)[:,None]; o[:,2]=Z0+h2; o[~on]=V[~on]; return o
    def thing(s,k,G,th): on=s.arm_skirt[k]; V=s.V[k]; ph=np.arctan2(V[:,1]-YC,V[:,0]); o=s.skin(k,V,G); T=s.tilt(V,ph,on,th); o[on]=T[on]@G[0][:,:3].T+G[0][:,3]; return o
    def hull(s,V,G,th):          # inside of the skirt of plates, for the robe
        on=V[:,2]<Z0-.004; T=s.tilt(V,np.arctan2(V[:,1]-YC,V[:,0]),on,th); return T@G[0][:,:3].T+G[0][:,3]
