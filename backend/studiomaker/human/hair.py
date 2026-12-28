"""Single hairs over the modelled hair: traced along its grooves, a little above its surface. strands_<name>.npz"""
import sys,numpy as np; from scipy.spatial import cKDTree; from scipy.sparse import coo_matrix,diags; from PIL import Image
NAME=sys.argv[1]; COUNT=int(sys.argv[2]) if len(sys.argv)>2 else 36000; A=dict(np.load(f"out/asset_{NAME}.npz")); v=A["v"].astype(float); f=A["f"]; n=len(v); rng=np.random.default_rng(2)
t=np.array(Image.open(f"out/{NAME}_base.png").convert("RGB")); uv=A["uv"].reshape(-1,3,2); c=np.zeros((n,3)); k=f.ravel(); u=uv.reshape(-1,2); c[k]=t[np.clip(((1-u[:,1])*t.shape[0]).astype(int),0,t.shape[0]-1),np.clip((u[:,0]*t.shape[1]).astype(int),0,t.shape[1]-1)]/255.; lum=c@[.3,.59,.11]; sat=c.max(1)-c.min(1)
E=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]); W=coo_matrix((np.ones(2*len(E)),(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),shape=(n,n)).tocsr(); W.data[:]=1; D=diags(1/np.maximum(np.asarray(W.sum(1)).ravel(),1))@W
N=np.zeros((n,3)); cr=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]); [np.add.at(N,f[:,i],cr) for i in range(3)]; N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12
eye=(A["eyeL"][:3]+A["eyeR"][:3])/2; chin=A["chin"]
# all measures here are for a face of the usual size; how large the head is depends on how the picture was framed
SC=.137/max(eye[2]-chin[2],.03); SC=1. if abs(SC-1)<.12 else SC; OTHER=SC!=1 or abs(eye[2]-.186)>.06; EC=np.array([eye[0],-.165,.186]) if OTHER else eye.copy(); back_=lambda p: (p-EC)/SC+eye0; eye0=eye.copy(); v=(v-eye)*SC+EC; chin=(np.asarray(chin)[:3]-eye)*SC+EC; eye=EC; print('size of the face',round(1/SC,2))
hair=(lum<.21)&(np.abs(v[:,0]-eye[0])<.26)&(v[:,2]>-.34)&((v[:,2]>chin[2]-.03)|(v[:,1]>.0)|((np.abs(v[:,0]-eye[0])>.06)&(v[:,2]>-.10)&(np.abs(v[:,0]-eye[0])<.16)))&(sat<.16)
hair|=(lum<.42)&(sat<.13)&(v[:,1]>.055)&(np.abs(v[:,0]-eye[0])<.175)&(v[:,2]>-.285)&(v[:,2]<eye[2]-.02)&(A['duv'][:,1]>0)
hair|=(lum<.60)&(sat<.17)&(v[:,1]>.045)&(np.abs(v[:,0]-eye[0])>.070)&(np.abs(v[:,0]-eye[0])<.19)&(v[:,2]>-.15)&(v[:,2]<eye[2]+.05)&(A['duv'][:,1]>0)      # locks behind the ears that were painted pale
hair|=(lum<.95)&((sat<.18)|((sat<.40)&(c[:,2]>c[:,0])))&(v[:,1]>-.03)&(np.abs(v[:,0]-eye[0])>.095)&(np.abs(v[:,0]-eye[0])<.21)&(v[:,2]>eye[2]-.02)&(v[:,2]<eye[2]+.24)      # and the gloss painted on the sides of the head
hair|=(c[:,2]>c[:,0]+.01)&(sat<.2)&(lum<.95)&(np.abs(v[:,0]-eye[0])>.092)&(np.abs(v[:,0]-eye[0])<.21)&(v[:,1]>-.112)&(v[:,2]>eye[2]-.045)&(v[:,2]<eye[2]+.24)
hair&=(v[:,2]>-.285)&~((v[:,2]<chin[2]-.055)&(v[:,1]<.052))
# below the hair a dark belt or hem may follow: it is wider than the hair and of another tint
br=c[:,2]-c[:,0]; top_=hair&(v[:,2]>eye[2]); w0=np.percentile(np.abs(v[hair&(v[:,1]>.03)&(v[:,2]<chin[2]-.04)&(v[:,2]>chin[2]-.12),0]-eye[0]),97) if (hair&(v[:,1]>.03)&(v[:,2]<chin[2]-.04)&(v[:,2]>chin[2]-.12)).sum()>50 else .18
lowz=v[:,2]<chin[2]-.15; hair&=~(lowz&((np.abs(v[:,0]-eye[0])>w0*1.03)|(br<np.median(br[top_])-.030)))
ends=np.full(60,-9.)          # seen from behind hair hangs down without a gap: what is dark again below a gap is something else
for q_ in range(60):
    zc_=np.sort(v[hair&(v[:,1]>.03)&(np.abs(v[:,0]-eye[0]-(q_-29.5)*.007)<.0055),2])[::-1]; g_=np.flatnonzero((np.diff(zc_)<-.014)&(zc_[1:]<chin[2]-.03)) if len(zc_)>8 else []
    if len(g_): ends[q_]=zc_[g_[0]]
got=ends>-5
if got.sum()>=5:
    from scipy.ndimage import median_filter; full_=np.where(got,ends,np.interp(np.arange(60),np.flatnonzero(got),ends[got])); full_=median_filter(full_,5); cb=np.clip(np.round((v[:,0]-eye[0])/.007+29.5).astype(int),0,59); mid_=np.abs((cb-29.5)*.007)<w0; low_e=float(full_[got].min()); hair&=~(lowz&(v[:,2]<np.where(mid_,full_[cb],low_e)-.006)); print("gap below the hair in",got.sum(),"columns, lowest end",round(low_e,3))
# a lock that the modeller let fly out behind the head is left away; long hair lies on the back
import json,os; PJ=json.load(open("person.json")) if os.path.exists("person.json") else {}; fly=np.zeros(n,bool)
if not PJ.get("tail"):
    dz=(v[:,2]-chin[2])/max(eye[2]-chin[2],.05); lim=eye[1]+np.interp(dz,[-1.5,0,1,1.9],[.42,.295,.245,.235]); fly=hair&(dz>-1.6)&(dz<1.9)&(v[:,1]>lim); print("flying lock",fly.sum(),"of",hair.sum()); hair&=~fly          # farther back than a head is deep
if OTHER: kf=.137; hair&=~((v[:,2]<chin[2]-.05*kf)&(v[:,1]-eye[1]>.52*kf)&(v[:,1]-eye[1]<1.22*kf))          # a dark collar round the neck is no hair
h=hair.astype(float)
for _ in range(6): h=D@h
hair&=h>.55
# direction of the hairs: in which the normals of the neighbourhood change least
nb=np.flatnonzero(hair); K=cKDTree(v[nb]); _,ii=K.query(v[nb],k=60,workers=-1); M=N[nb][ii]; M=M-M.mean(1,keepdims=True); S=np.einsum("nki,nkj->nij",M,M); P=np.eye(3)[None]-N[nb][:,:,None]*N[nb][:,None,:]; S=P@S@P+N[nb][:,:,None]*N[nb][:,None,:]*1e3; w,V=np.linalg.eigh(S); d=V[:,:,0]; conf=np.clip((w[:,1]-w[:,0])/(w[:,1]+1e-6),0,1)
for r in range(14):                      # a field of lines: average as tensors
    Q=np.einsum("ni,nj->nij",d,d)*conf[:,None,None]; Q=Q[ii[:,:40:2]].mean(1); Q=P@Q@P; w2,V2=np.linalg.eigh(Q); d=V2[:,:,2]; conf=np.clip(w2[:,2]-w2[:,1],0,1)+.02
print("hair vertices",len(nb),"of",n,"box",v[nb].min(0).round(2),v[nb].max(0).round(2)); np.savez(f"out/flow_{NAME}.npz",nb=nb,d=d,conf=conf); hm=h.copy(); hm[~hair]=0
for _ in range(3): hm=D@hm
if __name__=="__main__":
    # the form without its grooves: hairs lie on it like combed hair
    sm=v.copy(); Hm=diags(hair.astype(float))
    for _ in range(22): q_=D@sm; sm=np.where(hair[:,None],.35*sm+.65*q_,sm)
    ns=np.zeros((n,3)); c2=np.cross(sm[f[:,1]]-sm[f[:,0]],sm[f[:,2]]-sm[f[:,0]]); [np.add.at(ns,f[:,i],c2) for i in range(3)]
    for _ in range(4): ns=D@ns
    ns/=np.linalg.norm(ns,axis=1,keepdims=True)+1e-12; over=np.maximum(((v-sm)*ns).sum(1),0)          # how far the ridges stand out of it
    for _ in range(10): over=np.maximum(over*.985,D@over)
    N[nb]=ns[nb]; vs=sm+ns*(over*1.02)[:,None]
    for _ in range(3): vs=np.where(hair[:,None],.5*vs+.5*(D@vs),vs)
    # seeds spread evenly over the surface
    A_=np.linalg.norm(cr,axis=1); fh=np.flatnonzero(hair[f].all(1)); p=A_[fh]/A_[fh].sum(); fi=rng.choice(fh,COUNT,p=p); b=rng.dirichlet((1,1,1),COUNT); x=(vs[f[fi]]*b[...,None]).sum(1); Kh=K; STEP=.0085; half=16; paths=[]
    lift=rng.uniform(.0001,.0013,COUNT); stray=rng.random(COUNT)<.018; lift[stray]*=rng.uniform(1.5,3.5,stray.sum())
    def trace(sign):
        q=x.copy(); _,j=Kh.query(q); g=d[j]*sign; out=[]; alive=np.ones(COUNT,bool); left=rng.integers(2,16,COUNT)
        for s in range(half):
            _,j=Kh.query(q,k=6,workers=-1); w_=1.0; e=d[j]; e=e*np.sign((e*g[:,None]).sum(-1,keepdims=True)+1e-9); e=e.mean(1); e/=np.linalg.norm(e,axis=1,keepdims=True)+1e-9; g=.72*g+.28*e; g/=np.linalg.norm(g,axis=1,keepdims=True)+1e-9
            q2=q+g*STEP; dist,j2=Kh.query(q2,k=5,workers=-1); base=vs[nb][j2].mean(1); nn=N[nb][j2].mean(1); nn/=np.linalg.norm(nn,axis=1,keepdims=True)+1e-9; off=((q2-base)*nn).sum(1,keepdims=True); near=(dist[:,0]<.011)&((nn*N[nb][j2[:,0]]).sum(1)>.3)
            left=np.where(near,left,left-1); free=(~near)&(g[:,2]<-.80)&(dist[:,0]<.075)&(np.abs(q[:,0]-eye[0])>.060)&(left>0); q3=np.where(near[:,None],q2-off*nn,q2+np.array([0,0,-.0006])); alive&=near|free; q=np.where(alive[:,None],q3,q); out.append((q.copy(),np.where(near[:,None],nn,0),alive.copy()))
        return out
    a_,b_=trace(1),trace(-1); pts=np.stack([o[0] for o in b_[::-1]]+[x]+[o[0] for o in a_],1); _,j0=Kh.query(x); nn=np.stack([o[1] for o in b_[::-1]]+[N[nb][j0]]+[o[1] for o in a_],1); 
    seg=np.r_["1",np.zeros((COUNT,1)),np.cumsum(np.linalg.norm(np.diff(pts,axis=1),axis=2),1)]; good=seg[:,-1]>.030; T0=pts.shape[1]; T1=26; g_=np.linspace(0,1,T1)
    P2=np.empty((COUNT,T1,3)); N2=np.empty((COUNT,T1,3))
    for i in range(COUNT):
        L_=seg[i]+np.arange(T0)*1e-9; q_=g_*L_[-1]
        for a_i in range(3): P2[i,:,a_i]=np.interp(q_,L_,pts[i,:,a_i]); N2[i,:,a_i]=np.interp(q_,L_,nn[i,:,a_i])
    pts,nn,lift,stray=P2[good],N2[good],lift[good],stray[good]; COUNT=len(pts)
    for _ in range(9): pts[:,1:-1]=.5*pts[:,1:-1]+.25*(pts[:,:-2]+pts[:,2:])
    # root is the end that lies higher or nearer to the head's middle
    hc=np.array([eye[0],eye[1]+.10,eye[2]+.03]); flip=np.linalg.norm(pts[:,-1]-hc,axis=1)<np.linalg.norm(pts[:,0]-hc,axis=1); pts[flip]=pts[flip][:,::-1]; nn[flip]=nn[flip][:,::-1]
    T=pts.shape[1]; wave=np.sin(np.linspace(0,1,T)[None]*rng.uniform(4,11,COUNT)[:,None]+rng.uniform(0,6.3,COUNT)[:,None]); side=np.cross(nn,np.gradient(pts,axis=1)); side/=np.linalg.norm(side,axis=2,keepdims=True)+1e-9
    pts=pts+nn*(lift[:,None,None]*(1+.20*wave[...,None]))+side*(rng.normal(0,.0005,COUNT)[:,None]*wave)[...,None]
    _,jj=cKDTree(v).query(pts.reshape(-1,3),workers=-1); np.savez(f"out/strands_{NAME}.npz",p=back_(pts).astype(np.float32),bind=jj.reshape(COUNT,T).astype(np.int32),tint=rng.normal(0,1,COUNT).astype(np.float32),stray=stray,mask=hm.astype(np.float32),fly=fly); print("strands",pts.shape)
    from PIL import ImageDraw; im=Image.new("RGB",(1800,900),(120,130,140)); dr=ImageDraw.Draw(im)
    for ox,ax,sg in((450,(0,2),1),(1350,(1,2),1)):
        order=np.argsort(-pts[:,T//2,1] if ax[0]==0 else -np.abs(pts[:,T//2,0]))[::4]
        for i in order: q=pts[i]; dr.line([(ox+(a*sg-(eye[0] if ax[0]==0 else .1))*900,430-(b-.12)*900) for a,b in zip(q[:,ax[0]],q[:,ax[1]])],fill=(int(20+60*rng.random()),)*3)
    im.save("hairflow.jpg",quality=90)
