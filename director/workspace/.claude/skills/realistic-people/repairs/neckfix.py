# Third step after fixskin (hero.npz/strands from the originals): neck under the jaw in skin colour, blue gaps in the hair closed, neck inside the collar at the nape, stray cream patches at her coat's sides.
import numpy as np, os, shutil
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
S=lambda x: np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
for p in ("suniang","xingke"):
    o=f"real/people/{p}/out/"; H=dict(np.load(o+"hero.npz")); D=dict(np.load(o+"strands_hero.npz")); A=np.load(o+"asset_hero.npz"); m=D["mask"].copy(); hv,nv=H["hv"],H["nv"].copy()
    im=np.array(Image.open(o+"hfull_base.png" if not os.path.exists(o+"hface_base.png") else o+"hface_base.png").convert("RGB"))/255.; N=im.shape[0]; uv=np.zeros((len(hv),2)); uv[A["f"].ravel()]=A["uv"].reshape(-1,2); c=im[np.clip(((1-uv[:,1])*N).astype(int),0,N-1),np.clip((uv[:,0]*N).astype(int),0,N-1)]
    v=A["v"]; t=cKDTree(v); _,j=t.query(v,k=60,distance_upper_bound=.03); ok=j<len(v); mm=(np.r_[m,0][j]*ok).sum(1)/ok.sum(1); e=(A["eyeL"][:3]+A["eyeR"][:3])/2
    blue=(c[:,2]>c[:,0]+.015)&(v[:,2]>e[2]+.0)&(m>.0); mf=np.where(blue&(m<1),1.,m); add=blue&(m<.9)
    fd,_=cKDTree(A["fv"][A["fade"]>.02]).query(v); mf=np.where(fd<.006,m,mf); print(p,"hair closed",(mf-m>.1).sum()); D["mask"]=mf.astype(np.float32); np.savez(o+"strands_hero.npz",**D)
    zt=nv[:,2].max(); low=S((zt-.022-hv[:,2])/.018)*np.clip(1-m/.2,0,1); print("  neck tinted more",(low>H["htint"]+.3).sum()); H["htint"]=np.maximum(H["htint"],low).astype(np.float32)
    np.savez(f"work/near_{p}.npz",nv=nv,na=H["na"])
    zz=nv.reshape(-1,90,3).transpose(1,0,2); za=zz[:,:,2].mean(1); up=za>(.284 if p=="suniang" else .272); r0=np.flatnonzero(up)[np.argmin(za[up])]; q0=zz[r0]; c0=(q0.max(0)+q0.min(0))/2; h0=(q0.max(0)-q0.min(0))/2      # the neck goes on up inside the head instead of thinning out
    for r in np.flatnonzero(up):
        w=zz[r]; c1=(w.max(0)+w.min(0))/2; h1=np.maximum((w.max(0)-w.min(0))/2,1e-5); t_=np.clip((za[r]-za[r0])/.018,0,1); k_=np.array([1-.16*t_,1-.24*t_]) if p=='xingke' else 1-.18*(za[r]-za[r0])/max(np.ptp(za[up]),1e-6); w[:,:2]=c0[:2]+(np.array([0,-.004*t_]) if p=='xingke' else 0)+(w[:,:2]-c1[:2])/h1[:2]*h0[:2]*k_
    H["na"]=np.where(np.tile(up,len(nv)//90),1,H["na"]).astype(np.float32); print("  neck column",up.sum(),"rows, half width",h0.round(3))
    if p=="suniang":
        c_=S((nv[:,1]+.046)/.004)*S((.280-nv[:,2])/.003); print("  collar behind the slit",(c_>.5).sum()); H["nc"]=(H["nc"]*(1-c_[:,None])+np.array([.78,.74,.64])*c_[:,None]).astype(np.float32)      # her collar has a slit at the side: what shows there is the under-dress, not the neck
    k_=S((nv[:,1]+.045)/.03)*S((.272-nv[:,2])/.028)*(0. if p=="suniang" else .35); nv[:,1]=nv[:,1]*(1-k_)+(-.040+(nv[:,1]+.040)*.55)*k_; nv[:,0]*=1-.24*k_
    H["nv"]=nv.astype(np.float32); np.savez(o+"hero.npz",**H)
o="real/people/suniang/out/"; H=np.load(o+"hero.npz"); src=o+"hfull_base.png"; im=np.array(Image.open(src).convert("RGB")).astype(float)/255; N=im.shape[0]; bv,bf,uv=H["bv"],H["bf"],H["buv"]; u=uv.mean(1); c=im[np.clip(((1-u[:,1])*N).astype(int),0,N-1),np.clip((u[:,0]*N).astype(int),0,N-1)]; q=bv[bf].mean(1); k=(c.mean(1)>.42)&(c.max(1)-c.min(1)<.28)&(np.abs(q[:,0])>.055)&(q[:,2]>-.2)&(c[:,2]<c[:,1]+.02)&(H["bfront"][bf].mean(1)<.5)
M=Image.new("L",(N,N)); d=ImageDraw.Draw(M); [d.polygon([(float(a)*N,(1-float(b))*N) for a,b in t_],fill=255,outline=255) for t_ in uv[k]]; from scipy.ndimage import binary_dilation as bd; w=bd(np.asarray(M)>0,iterations=7)&(im.mean(2)>.27)&(im.max(2)-im.min(2)<.30); im[w]=np.array([.12,.27,.28])*(im[w].mean(1,keepdims=True)/.6); Image.fromarray((np.clip(im,0,1)*255).astype(np.uint8)).save(src); print("cream patches",k.sum(),w.mean().round(4))

# design hair: no blue-grey in the painted ground under the strands
from scipy.ndimage import gaussian_filter as gf
for p in ("suniang","xingke"):
    for f in (f"real/people/{p}/in/hface_design.png",f"real/people/{p}/out/hface_base.png"):
        org=f[:-4]+"_blue.png"
        if not os.path.exists(org): shutil.copy(f,org)
        I=np.array(Image.open(org).convert("RGB")).astype(float)/255; h=I.shape[0]; l=I@[.3,.59,.11]; w=np.clip((I[...,2]-I[...,0]-.004)/.02,0,1)*np.clip((.62-l)/.12,0,1)
        if "design" in f: w[int(h*.52):]=0
        w=gf(w,h/2048)[...,None]; I=I*(1-w)+(np.minimum(l,.16+.0*l)[...,None]*np.array([1.06,.98,.92]))*w; Image.fromarray((np.clip(I,0,1)*255).astype(np.uint8)).save(f); print(p,"hair neutral",f[-16:],w.mean().round(3))
