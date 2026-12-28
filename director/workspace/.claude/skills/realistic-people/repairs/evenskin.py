# After fixskin: towards the rim of the face the texture passes in a wide, soft band into exactly the skin colour of the head; small dark specks go (own features stay).
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter as gf, label, find_objects, median_filter
S=lambda x: np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
def blur(a,m,s): w=np.maximum(gf(m.astype(float),s),1e-3); return np.stack([gf(a[...,c]*m,s)/w for c in range(3)],-1)
for pid in ("suniang","xingke"):
    src=f"real/people/{pid}/in/hface_skin.png"; A=np.load(f"real/people/{pid}/out/asset_hero.npz"); H=np.load(f"real/people/{pid}/out/hero.npz"); T=np.asarray(H["tone"],float)
    im=np.array(Image.open(src).convert("RGB")).astype(float)/255; N=im.shape[0]; u=A["fduv"]; X=u[:,0]*N; Y=(1-u[:,1])*N; fv=A["fv"]; f=A["fade"]; e=(A["eyeL"][:3]+A["eyeR"][:3])/2
    ins=f>.5; bx=[int(X[ins].min())-120,int(X[ins].max())+120,int(Y[ins].min())-120,int(Y[ins].max())+120]; x0,x1,y0,y1=[max(0,b) for b in bx]; I=im[y0:y1,x0:x1].copy(); h,w=I.shape[:2]
    # per pixel: height/side on the face, fade, distance to the rim in metres
    g=6; gy,gx=np.mgrid[y0:y1:g,x0:x1:g]; P=np.c_[gx.ravel(),gy.ravel()]; d,i=cKDTree(np.c_[X,Y]).query(P,k=4); wi=1/(d+1.); wi/=wi.sum(1,keepdims=True); up=lambda a: np.asarray(Image.fromarray(a.reshape(gx.shape).astype(np.float32)).resize((w,h),Image.BICUBIC))
    q=(wi[...,None]*fv[i]).sum(1); mo=(np.abs(fv[:,0]-e[0])<.036)&(np.abs(fv[:,2]-e[2]+.08)<.022)|(np.abs(fv[:,0]-e[0])<.056)&(np.abs(fv[:,2]-e[2])<.02); rim=fv[(f>.05)&(f<.95)&~mo]; dr=cKDTree(rim).query(q)[0]; F=up((wi*f[i]).sum(1)); D=up(dr); DX=up(q[:,0]-e[0]); DZ=up(q[:,2]-e[2]); D=np.where(F<.5,0,D)
    kk=(A['fade']>.9)&(np.abs(fv[:,2]-e[2])<.09); pz=np.polyfit(Y[kk],fv[kk,2]-e[2],1); pxx=np.polyfit(X[kk],fv[kk,0]-e[0],1); LZ=np.arange(y0,y1)[:,None]*pz[0]+pz[1]; LX=np.abs(np.arange(x0,x1)[None]*pxx[0]+pxx[1]); print('mouth z',round(float(A['mouth'][2]-e[2]),3)); mz=float(A['mouth'][2]-e[2]); L=I@[.3,.59,.11]; loc=median_filter(np.asarray(Image.fromarray((L*255).astype(np.uint8)).resize((w//4,h//4),Image.BOX)),21).astype(float)/255; loc=np.asarray(Image.fromarray(loc.astype(np.float32)).resize((w,h),Image.BICUBIC)); k=(F>.3)
    a=np.abs(DX); brow=(a<.066)&(DZ>.006)&(DZ<.046); eye=(a<.056)&(np.abs(DZ)<.018); nose=(a<.022)&(DZ<-.03)&(DZ>-.062); mouth=(a<.034)&(DZ<-.062)&(DZ>-.098); feat=brow|eye|nose|mouth|((LX<.036)&(np.abs(LZ-mz)<.020))
    dark=(L<loc-.045)&k&~feat; dark=gf(dark.astype(float),3)>.12; lb,n=label(dark); c=0; bad=np.zeros_like(dark); px=np.median(np.linalg.norm(np.diff(np.c_[X,Y][:200],axis=0),axis=1)/np.maximum(np.linalg.norm(np.diff(fv[:200],axis=0),axis=1),1e-6))
    for j,s in enumerate(find_objects(lb),1):
        hh,ww=s[0].stop-s[0].start,s[1].stop-s[1].start
        cx,cz=DX[s].mean(),DZ[s].mean()
        if pid=='suniang' and .025<cx<.05 and -.05<cz<-.02 and max(hh,ww)>.0012*px: print('  mole kept',cx.round(3),cz.round(3)); continue
        if max(hh,ww)<.006*px: bad[s]|=lb[s]==j; c+=1
    # brows: only the really dark and brown part of the box is brow
    bm=gf((brow&(L<np.median(L[k])*.80)&(D>.004)).astype(float),10); bm=np.clip(bm*2.5,0,1)*S((LZ-.0125)/.005)*S((LX-.0085)/.004)
    good=k&~bad&(L>np.median(L[k&~feat])*.62)&~brow; low=blur(I,good,.006*px); fine=I-blur(I,k&~bad,6.); I2=np.where(gf(bad*1.,4)[...,None]>.05,low+fine*0,I); ba=np.clip(gf(bad*1.,5)*2.2,0,1)[...,None]; I2=I*(1-ba)+(blur(I,good,14.))*ba
    mid=np.median(low[(D>.02)&(F>.9)&~feat],0); print(pid,"px/m",round(px),"specks",c,"face",(mid*255).round(),"tone",(T*255).round())
    wr=S((.021-D)/.017)*(1-bm); wr=np.where(F<.5,1-bm,wr); wr=wr*(1-np.clip(gf((((LX<.036)&(np.abs(LZ-mz)<.020))|((LX<.058)&(np.abs(LZ)<.020))).astype(float),14),0,1)); det=np.clip(I2-gf(I2,(12,12,0)),-.03,.03); I3=I2*(1-wr[...,None])+(T+det*np.clip(D/.01,0,1)[...,None])*wr[...,None]
    # towards the casting picture: no grey or blue left in the skin, soft and even cheeks, a little colour; brows, lids, lips and nostrils stay as painted
    SOFT_,CHR,BLUSH={"suniang":(.62,.80,.075),"xingke":(.35,.85,.015)}[pid]
    e0=np.abs(A["eyeL"][0]-A["eyeR"][0])/2; lidz=(np.abs(LX-e0)<.0165)&(np.abs(LZ)<.0125); lips_=(LX<.031)&(np.abs(LZ-mz)<.0135); nos=(LX<.017)&(LZ<-.040)&(LZ>-.058)
    mole=(pid=='suniang')&(np.hypot(DX-.039,DZ+.026)<.0022); keep=np.clip(gf((lidz|lips_|nos).astype(float),9)*1.15,0,1); keep=np.maximum(keep,np.clip(gf(mole.astype(float),2)*1.2,0,1)); keep=np.maximum(keep,np.clip(gf((bm>.35).astype(float),7)*1.3,0,1)); fr=(1-keep)*np.clip(F*2,0,1)
    sk=(keep<.25)&(F>.5); lo1=blur(I3,sk,.0060*px); lo2=blur(I3,sk,.0013*px); Lm=lambda z:(z@[.3,.59,.11])[...,None]
    ton=T/(T@[.3,.59,.11]); midl=np.median(Lm(lo1)[sk]); l1=Lm(lo1); nsz=np.clip(gf(((LX<.021)&(LZ<.012)&(LZ>-.066)).astype(float),14),0,1)[...,None]; l1=l1+(np.maximum(l1,midl*.97)-l1)*(.65-.50*nsz)          # dark hollows are lifted, light stays
    base=l1*(ton*CHR+lo1/Lm(lo1)*(1-CHR)); smooth=base+(lo2-lo1)*(1-SOFT_*(1-.7*nsz))+(I3-lo2)*(.9 if pid=="xingke" else .75)
    ch=np.exp(-((LX-.040)/.017)**2-((LZ+.040)/.017)**2)[...,None]*BLUSH; smooth=smooth*(1+ch*np.array([.55,-.55,-.35])); ff=fr[...,None]; ff=ff*np.clip((F-.5)/.3,0,1)[...,None]; smooth=np.nan_to_num(smooth,nan=.6); I3=I3*(1-ff)+smooth*ff
    # greys right beside the eye corner and under the brow end too: colour only, the drawing of the lid stays
    lm_=Lm(I3); grey=np.clip(((I3[...,0]-I3[...,2])/np.maximum(I3[...,0],.05)-.10)/.14,0,1); gz=(1-grey)*(F>.4)*np.clip((lm_[...,0]-.22)/.12,0,1)*(1-np.clip(gf(lips_*1.,6)*1.2,0,1)); I3=np.nan_to_num(I3*(1-gz[...,None])+lm_*ton*gz[...,None],nan=.6)
    if pid=="suniang": lw=np.clip(gf(lips_*1.,5),0,1)*np.clip(((I3[...,0]-I3[...,1])/np.maximum(I3[...,0],.05)-.30)/.10,0,1); lg=Lm(I3); I3=I3*(1-lw[...,None])+(lg*1.07+(I3-lg)*.90)*lw[...,None]; md=np.hypot(DX-.0385,DZ+.0265); mo_=np.clip((.00115-md)/.0007,0,1)[...,None]; I3=I3*(1-mo_*.8)+np.array([.33,.19,.15])*mo_*.8
    from scipy.ndimage import distance_transform_edt as edt
    ot=edt(F<.45); I3=np.where((ot>0)[...,None],I3*(1-np.clip(ot/8,0,1)[...,None])+T*np.clip(ot/8,0,1)[...,None],I3) if True else I3
    far=np.where(ot<90,1.,0.); im[y0:y1,x0:x1]=I3*far[...,None]+I*(1-far[...,None]); Image.fromarray((np.clip(im,0,1)*255).astype(np.uint8)).save(src)
    B=Image.new("RGB",(1000,560)); [B.paste(Image.fromarray((np.clip(z,0,1)*255).astype(np.uint8)).resize((500,560)),(500*j,0)) for j,z in enumerate((I,im[y0:y1,x0:x1]))]; B.save(f"work/ev_{pid}.jpg",quality=92)
