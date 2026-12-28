"""Plain pictures of both sides of both hands (fingers up), for the painter; and the frames to lay the painting back. in/hand_{l,r}_{palm,back}.png, out/hand_uv.npz"""
import numpy as np; from PIL import Image; from ras import raster; from hv import v,w,n,f
H=dict(np.load("out/hands_hero.npz")); SZ,SC=1024,4300; out={}
VN=np.zeros_like(v); cr=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]); [np.add.at(VN,f[:,k],cr) for k in range(3)]; VN/=np.linalg.norm(VN,axis=1,keepdims=True)+1e-12
for q in "lr":
    L,N,S,o=[H[q+k] for k in("_L","_N","_S","_o")]; used=np.zeros(len(v),bool); used[H[q+"_ids"]]=1; used|=w[:,n.index("fore_"+q)]>.5; F=f[used[f].all(1)]; F=F[np.ptp(v[F][:,:,2],axis=1)<.05]
    for side,sg in(("palm",1),("back",-1)):
        d=v-o; m=1 if np.dot(np.cross(S*sg,L),N*sg)>0 else -1          # what is right in the picture seen from that side
        X=SZ/2+(d@S)*sg*m*SC; Y=SZ*.55-((d@L)-.075)*SC; Z=-(d@N)*sg; D,I,B=raster(np.c_[X,Y,Z],F,SZ,SZ); h=I>=0; nn=(VN[F[I[h]]]*B[h][...,None]).sum(1); nn/=np.linalg.norm(nn,axis=1,keepdims=True)+1e-9; sh=.62+.38*np.clip(nn@(N*sg*.85+L*.35-S*.3*sg*m),0,1); sk=(H["skin"][F[I[h]]]*B[h]).sum(1)[:,None]; col=np.array([232,190,172.])*sk+np.array([46,44,50.])*(1-sk); g=np.full((SZ,SZ,3),214.); g[h]=col*sh[:,None]; Image.fromarray(np.clip(g,0,255).astype(np.uint8)).save(f"in/hand_{q}_{side}.png"); out[f"{q}_{side}"]=np.stack([X/SZ,1-Y/SZ],1).astype(np.float32); out[f"{q}_{side}_n"]=(VN@(N*sg)).astype(np.float32)
np.savez("out/hand_uv.npz",**out)
