# After model: neck and head get the skin colour of the face in the picture; the band where the fitted face passes into the head loses the painted hair shade. Original kept as hero_orig.npz
import numpy as np, os, shutil
from PIL import Image
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
def islands(o,A):
    """Small dark spots before the hairline (ends of the brows) were taken for hair: no hairs grow there."""
    if not os.path.exists(o+"strands_orig.npz"): shutil.copy(o+"strands_hero.npz",o+"strands_orig.npz")
    D=dict(np.load(o+"strands_orig.npz")); m=D["mask"].copy(); f=A["f"]; k=m>.10; E=np.concatenate([f[:,[0,1]],f[:,[1,2]]]); E=E[k[E].all(1)]; n,l=connected_components(coo_matrix((np.ones(len(E)),(E[:,0],E[:,1])),shape=(len(m),)*2),False); c=np.bincount(l[k],minlength=n); big=c.argmax(); e=(A["eyeL"][:3]+A["eyeR"][:3])/2
    d,_=cKDTree(A["fv"][A["fade"]>.02]).query(A["v"]); sp=k&(l!=big)&(d<.03); near=k&(d<.004)&(np.abs(A["v"][:,2]-e[2]-.03)<.035); root=D["p"][:,0]; q=D["p"][:,:14].reshape(-1,3); dq=cKDTree(A["fv"][A["fade"]>.02]).query(q)[0].reshape(-1,14); zq=D["p"][:,:14,2]-e[2]
    bad=(sp|near)[D["bind"][:,0]]|(((dq<.007)&(zq>-.03)&(zq<.055)).mean(1)>.5); print(o,"spots",sp.sum(),"near",near.sum(),"hairs dropped",bad.sum(),"of",len(bad)); m[sp|near]=0; D["mask"]=m
    for x in ("p","bind","tint","stray"): D[x]=D[x][~bad]
    np.savez(o+"strands_hero.npz",**D); return m,bad
S=lambda x: np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
R1=.0095; DS={"suniang":.72,"xingke":.62}; NK={"suniang":.86,"xingke":.88}; T_={"suniang":np.array([199,151,135])/255.,"xingke":np.array([180,132,114])/255.}
for pid in ("suniang","xingke"):
    o=f"real/people/{pid}/out/"
    if not os.path.exists(o+"hero_orig.npz"): shutil.copy(o+"hero.npz",o+"hero_orig.npz")
    H=dict(np.load(o+"hero_orig.npz")); A=np.load(o+("asset_orig.npz" if os.path.exists(o+"asset_orig.npz") else "asset_hero.npz")); m,_drop=islands(o,A); skin=np.array(Image.open(f"real/people/{pid}/in/hface_skin.png").convert("RGB"))/255.
    u=A["fduv"]; fc=skin[np.clip(((1-u[:,1])*skin.shape[0]).astype(int),0,skin.shape[0]-1),np.clip((u[:,0]*skin.shape[1]).astype(int),0,skin.shape[1]-1)]; fv=A["fv"]; e=(A["eyeL"][:3]+A["eyeR"][:3])/2; dx=np.abs(fv[:,0]-e[0]); dz=fv[:,2]-e[2]
    side=(dx>.045)&(dx<.075)&(dz<-.03)&(dz>-.12); brow=(dx<.05)&(dz>.045)&(dz<.07); cheek=(np.abs(dx-.045)<.012)&(np.abs(dz+.05)<.015); q=[np.median(fc[k],0) for k in (side,brow,cheek)]; print(pid,"side/forehead/cheek",[(x*255).round() for x in q],[k.sum() for k in (side,brow,cheek)])
    new=T_[pid]; old=H["tone"].copy(); print("  tone",(old*255).round(),"->",(new*255).round())
    H["nc"]=(np.clip(H["nc"]*(new/np.median(H["nc"],0))*NK[pid],0,1)).astype(np.float32); H["tone"]=new
    f=A["fade"]; tr=fv[(f>.02)&(f<.98)&(dz>-.02)]; print("  transition points",len(tr),"height",(tr[:,2]-e[2]).min().round(3),(tr[:,2]-e[2]).max().round(3)); d,_=cKDTree(tr).query(A["v"]); d2,_=cKDTree(fv[f>.02]).query(A["v"]); mk_=m[cKDTree(A['v']).query(A['v'],k=40)[1]].mean(1); add=np.clip(1-(mk_-.10)/.20,0,1)*np.maximum(S((.026-d)/.014)*S((A["v"][:,2]-e[2]+.02)/.02),S((.070-d2)/.03)*S((A["v"][:,2]-A["chin"][2]+.03)/.02))*np.clip(1-m/.25,0,1); p=(H["hv"]-H["T"])/H["s"]; dd,ii=cKDTree(A["v"]).query(p); print("  match",np.percentile(dd,[50,95,100]).round(4)); a=np.where(dd<.006,add[ii],0); H["htint"]=np.maximum(H["htint"],a).astype(np.float32); print("  tinted",(a>.5).sum())
    # the same band in the picture that lies on the face: the grey of the hair shade and the end of the brow give way to clean skin
    src=f"real/people/{pid}/in/hface_skin.png"; org=src[:-4]+"_orig.png"
    if not os.path.exists(org): shutil.copy(src,org)
    im=np.array(Image.open(org).convert("RGB")).astype(float)/255; Hh=im.shape[0]; X=u[:,0]*Hh; Y=(1-u[:,1])*Hh; k=(np.abs(dx)<.06)&(np.abs(dz)<.06); sc=np.median(np.abs(X[k]-np.median(X[k]))[np.abs(dx[k])>.02]/np.abs(fv[k,0]-np.median(fv[k,0]))[np.abs(dx[k])>.02]); print("  px per m",round(sc))
    from scipy.ndimage import gaussian_filter as gf
    q8=8; sm=np.asarray(Image.fromarray((im*255).astype(np.uint8)).resize((Hh//q8,Hh//q8),Image.BOX)).astype(float)/255; L_=sm@[.3,.59,.11]; yy,xx=np.mgrid[0:sm.shape[0],0:sm.shape[1]]*q8; inf=cKDTree(np.c_[X,Y][f>.3]).query(np.c_[xx.ravel(),yy.ravel()])[0].reshape(L_.shape)/sc<.004; sat_=(sm[...,0]-sm[...,1]); ref=np.median(L_[inf]); skinok=inf&(L_>ref*.62)&(sat_<np.percentile(sat_[inf],90)); G_=.0085*sc/q8; lo=gf(L_*skinok,G_)/np.maximum(gf(skinok*1.,G_),1e-3); lo=np.where(gf(skinok*1.,G_)>.04,lo,ref); goal=np.percentile(lo[skinok],62); gain=np.clip((goal/lo)**DS[pid],.85,1.55); edge=np.clip(gf(inf*1.,2.),0,1); gain=1+(gain-1)*edge; print("  shade evened, gain",np.percentile(gain[inf],[5,50,95]).round(2)); gain=np.asarray(Image.fromarray(gain.astype(np.float32)).resize((Hh,Hh),Image.BICUBIC)); im=np.clip(im*gain[...,None],0,1)
    t_=np.c_[X,Y][(f>.02)&(f<.98)&(dz>-.035)]; g=8; gy,gx=np.mgrid[0:Hh:g,0:Hh:g]; dd2=cKDTree(t_).query(np.c_[gx.ravel(),gy.ravel()])[0].reshape(gx.shape)/sc; hz=np.interp(gy,np.sort([np.median(Y[np.abs(dz-q)<.004]) for q in (.03,-.05)]),[1.,0.]); w=S((R1-dd2)/(R1-.007))*np.clip(hz,0,1)
    w=np.array(Image.fromarray((w*255).astype(np.uint8)).resize((Hh,Hh),Image.BICUBIC)).astype(float)/255; lum=im@[.3,.59,.11]; from scipy.ndimage import gaussian_filter as gf; low=np.stack([gf(im[...,c_],60) for c_ in range(3)],-1); det=np.clip(im-low,-.05,.05)
    k9=(np.abs(dx)<.07)&(np.abs(dz)<.07); az=np.polyfit(Y[k9],dz[k9],1); ax=np.polyfit(X[k9],fv[k9,0]-e[0],1); DZ=np.arange(Hh)[:,None]*az[0]+az[1]; DX=np.abs(np.arange(Hh)[None]*ax[0]+ax[1]); lowl=low@[.3,.59,.11]
    brow_=S((.072-DX)/.012)*S((DZ-.010)/.004)*S((.052-DZ)/.004); refl=np.median(lum[(DX<.05)&(np.abs(DZ+.045)<.02)]); hairy=gf((((lum<refl*.60)|(im[...,2]>im[...,0]+.02))&(brow_<.5)).astype(float),7); w=np.maximum(w*.40,w*np.clip(hairy*2.2,0,1))*(1-brow_)
    tgt=T_[pid]; out=im*(1-w[...,None])+(tgt+det*.8)*w[...,None]; Image.fromarray((np.clip(out,0,1)*255).astype(np.uint8)).save(src)
    np.savez(o+"hero.npz",**H)
    # the head's surface is drawn up to the face where one passes into the other, so that no groove is left
    if not os.path.exists(o+"asset_orig.npz"): shutil.copy(o+"asset_hero.npz",o+"asset_orig.npz")
    B=dict(np.load(o+"asset_orig.npz")); v=B["v"].astype(float); fv=B["fv"].astype(float); fq=B["fq"]; nn=np.zeros_like(fv); c_=np.cross(fv[fq[:,2]]-fv[fq[:,0]],fv[fq[:,3]]-fv[fq[:,1]]); [np.add.at(nn,fq[:,i],c_) for i in range(4)]; nn/=np.linalg.norm(nn,axis=1,keepdims=True)+1e-12
    ctr=np.array([e[0],e[1]+.08,e[2]]); tr_=np.flatnonzero((f>.02)&(f<.98)&(fv[:,2]-e[2]>-.06)&(np.linalg.norm(nn,axis=1)>.5)); nn[((fv-ctr)*nn).sum(1)<0]*=-1
    dd3,jj=cKDTree(fv[tr_]).query(v,k=6); wj=1/(dd3+.0015); N_=(nn[tr_][jj]*wj[...,None]).sum(1); N_/=np.linalg.norm(N_,axis=1,keepdims=True); P_=(fv[tr_][jj]*wj[...,None]).sum(1)/wj.sum(1,keepdims=True); gap=((P_-v)*N_).sum(1)-.0004; w3=S((.018-dd3[:,0])/.012)*(np.abs(gap)<.009)*np.clip(1-m/.25,0,1)*(((v-ctr)*N_).sum(1)>0)
    print("  gap at the seam mm",np.percentile(gap[w3>.5]*1000*H["s"]*1.9,[5,50,95]).round(1),"points",(w3>.5).sum()); F_=B["f"]; E_=np.sort(np.concatenate([F_[:,[0,1]],F_[:,[1,2]],F_[:,[2,0]]]),1); ue,ce=np.unique(E_,axis=0,return_counts=True); bd=np.unique(ue[ce==1]); near_=cKDTree(fv).query(v[bd])[0]<.012; bd=bd[near_]; mid=v[ue[ce==1]].mean(1); db=cKDTree(np.r_[v[bd],mid]).query(fv)[0]; us=np.unique(F_); dh=cKDTree(v[us]).query(fv)[0]; sd=np.where(dh>.0032,-db,db); hgt=S((fv[:,2]-e[2]+.045)/.02); f2=np.maximum(f,(1-S((sd-.003)/.007))*hgt); print("  face reaches farther at",(f2-f>.2).sum(),"points"); B["fade"]=f2.astype(np.float32); v2=v+N_*(gap*w3)[:,None]
    # under the face itself the head's skin lies 3 mm deeper, so that it never comes through
    dn,jn=cKDTree(fv).query(v2,k=4); wn=1/(dn+.0008); Pn=(fv[jn]*wn[...,None]).sum(1)/wn.sum(1,keepdims=True); Nn=(nn[jn]*wn[...,None]).sum(1); Nn/=np.linalg.norm(Nn,axis=1,keepdims=True)+1e-9; full=(f2[jn]*wn).sum(1)/wn.sum(1); inr=cKDTree(fv[f2<.9]).query(Pn)[0]; dep=-.0042*S((full-.90)/.08)*S(inr/.007); g2=((Pn-v2)*Nn).sum(1)+dep; hit=(dn[:,0]<.012)&(full>.9)&(g2<0)&(g2>-.012)&(((v2-ctr)*Nn).sum(1)>0)&(fv[jn[:,0],2]-e[2]>-.115); v2=v2+Nn*(g2*hit)[:,None]; print("  pushed under",hit.sum()); B["v"]=v2.astype(np.float32); np.savez(o+"asset_hero.npz",**B)
