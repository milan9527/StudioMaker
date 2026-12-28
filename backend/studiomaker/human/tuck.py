"""Frame by frame: trousers that would stand out of the skirt are pressed back under it. tuck.npz: which points, how far"""
import numpy as np,mpv,cloth; from scipy.spatial import cKDTree; from scipy.sparse import coo_matrix,diags
H,Q,SK=mpv.H,mpv.Q,mpv.SK; v=mpv.v; tr=np.flatnonzero((H["trous"]>.25)&(v[:,2]<.05)); f=H["bf"]; n=len(v); E=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),1),axis=0); m=np.full(n,-1); m[tr]=np.arange(len(tr)); e=m[E]; e=e[(e>=0).all(1)]; W=coo_matrix((np.ones(2*len(e)),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),shape=(len(tr),)*2).tocsr(); W=diags(1/np.maximum(np.asarray(W.sum(1)).ravel(),1))@W
P0=SK.rest.reshape(-1,3); has=SK.has.copy(); has=has.reshape(-1); names=mpv.names; nm=mpv.nm; D=np.load(mpv.TAKE+"skirt.npz")["d"]; N=len(D); off=np.zeros((N,len(tr),3),np.float32); E0=np.repeat(SK.er,cloth.CZ,0)
out=np.flatnonzero((H["outer"]>.55)&(H["cloth"]>.35)&(v[:,2]<.05)); bv=H["bv"].astype(float); J=mpv.J; rad=v[out,:2]-J["pelvis"][:2]; ang=np.round((np.arctan2(rad[:,0],-rad[:,1])/(2*np.pi)+.5)*120).astype(int)%120; zz=np.round(v[out,2]*70).astype(int); r=np.hypot(*rad.T); key=ang*1000+zz+500; mx={}; 
for k,x in zip(key,r): mx[k]=max(mx.get(k,0),x)
out=out[np.array([x>mx[k]-.004 for k,x in zip(key,r)])]; dirs=v[out,:2]-J["pelvis"][:2]; dirs=np.c_[dirs/np.linalg.norm(dirs,axis=1,keepdims=True),np.zeros(len(out))]; print("trousers",len(tr),"skirt face",len(out))
KEY=[i for i in range(N) if i%5==0 or i==N-1 or Q['moving'][i]>.03]          # standing changes slowly
for i in KEY:
    x=mpv.at(i,tucked=False); R=Q["R"][i,0]; t=cKDTree(x[out]); d,j=t.query(x[tr],k=4,distance_upper_bound=.045); ok=np.isfinite(d[:,0]); jj=np.minimum(j,len(out)-1); w=np.where(np.isfinite(d),1/(d+.002),0); e_=(dirs@R.T)[jj]; s=(((x[tr][:,None]-x[out][jj])*e_).sum(2)*w).sum(1)/np.maximum(w.sum(1),1e-9); en=(e_*w[...,None]).sum(1); en/=np.linalg.norm(en,axis=1,keepdims=True)+1e-9; push=np.where(ok&(s>-.011)&(s<.07),s+.011,0); lat=np.linalg.norm((x[tr]-x[out][jj[:,0]])-en*((x[tr]-x[out][jj[:,0]])*en).sum(1,keepdims=True),axis=1); push*=np.clip((.016-lat)/.008,0,1); q=push.copy()
    for _ in range(4): q=np.maximum(q*.9+0*q,W@q); 
    q=np.maximum(q,push); off[i]=-en*q[:,None]
for a_,b_ in zip(KEY,KEY[1:]):
    for j_ in range(a_+1,b_): u_=(j_-a_)/(b_-a_); off[j_]=off[a_]*(1-u_)+off[b_]*u_
any_=np.abs(off).max((0,2))>1e-4; k=np.array([.25,.5,.25]); o=off[:,any_]; o=np.stack([o[np.clip(np.arange(N)+a,0,N-1)] for a in(-1,0,1)],0); o=np.maximum.reduce(np.abs(o))*np.sign(o[1]) if False else o[1]; np.savez(mpv.TAKE+"tuck.npz",ids=tr[any_].astype(np.int32),d=o.astype(np.float16)); print("points pressed",any_.sum(),"most cm",np.linalg.norm(off,axis=2).max().round(3)*100)
