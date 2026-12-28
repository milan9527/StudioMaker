import sys,math,numpy as np,trimesh; from PIL import Image; from ras import *; from scipy.interpolate import RBFInterpolator; from scipy.spatial import cKDTree
import scipy.ndimage as nd
NAME,GLB=sys.argv[1:3]; DIST=.5/math.tan(.1); Z=np.load(__import__("os").path.dirname(__file__)+"/ict.npz"); mats=list(Z["mats"]); C=np.load(__import__("os").path.dirname(__file__)+"/corr.npz"); L=np.load(f"out/lm_{NAME}.npy"); R=2048
B=lambda v: np.stack([v[...,0],-v[...,2],v[...,1]],-1); n0=B(Z["n"]).astype(float); I=B(Z["I"]).astype(float); T,M=tris(Z["F"],Z["M"])
def proj(p): k=DIST/(DIST+p[...,1]); return np.stack([(.5+p[...,0]*k)*R,(.5-p[...,2]*k)*R,DIST+p[...,1]],-1)
def back(uv,y): k=(DIST+y)/DIST; return np.stack([(uv[...,0]/R-.5)*k,y,(.5-uv[...,1]/R)*k],-1)
m=trimesh.load(GLB,process=False,force="mesh"); g=np.asarray(m.vertices); g=np.stack([-g[:,0],g[:,2],g[:,1]],1); G=np.asarray(m.faces); q=proj(g); q2=q.copy(); q2[:,:2]/=2; Dg,Ig,Bg=raster(q2.astype(float),G.astype(np.int64),R//2,R//2); depth=np.where(Dg<1e8,Dg-DIST,np.nan); print("mesh",g.min(0).round(3),g.max(0).round(3))
np.save(f"out/depth_{NAME}.npy",depth); d=depth.copy(); lo,hi=np.nanpercentile(d,2),np.nanpercentile(d,60); Image.fromarray((np.nan_to_num((hi-d)/(hi-lo),nan=0).clip(0,1)*255).astype(np.uint8)).save(f"out/depth_{NAME}.png")
at=lambda uv: nd.map_coordinates(np.nan_to_num(depth,nan=9),[uv[:,1]/2,uv[:,0]/2],order=1)

IDX={k:np.unique(Z["F"][np.isin(Z["M"],[mats.index(x) for x in v])]) for k,v in dict(face=["M_Face"],lash=["M_EyeLashes"],sclL=["M_ScleraLeft"],sclR=["M_ScleraRight"],irL=["M_IrisLeft"],irR=["M_IrisRight"],teeth=["M_Teeth"],gum=["M_GumsTongue"]).items()}
for k in IDX: IDX[k]=IDX[k][IDX[k]>=0]
ok=C["ok"].copy(); tri,bar=C["tri"],C["bary"]; pt=lambda v,t=None,b=None: (v[(tri if t is None else t)]*(bar if b is None else b)[...,None]).sum(-2)
# contour of the eye openings: where eyeball meets lid when nothing is in front
S0=1024; k0=S0/34; P0=np.stack([S0/2+n0[:,0]*k0,S0/2-(n0[:,2]+1)*k0,n0[:,1]],1); see=np.isin(M,[mats.index(x) for x in mats if x not in("M_EyeLashes","M_LacrimalFluid","M_EyeOcclusion","M_EyeBlend")]); T1,M1=T[see],M[see]; D1,I1,B1=raster(P0,T1,S0,S0); mm=np.where(I1>=0,M1[I1],-1)
UP={-1:[246,161,160,159,158,157,173],1:[466,388,387,386,385,384,398]}; LO={-1:[7,163,144,145,153,154,155],1:[249,390,373,374,380,381,382]}; CO={-1:(33,133),1:(263,362)}
et,eb,ed=[],[],[]
for sg in(-1,1):
    side=np.sign(np.arange(S0)-S0/2)[None]==sg; E=np.isin(mm,[mats.index(x) for x in("M_ScleraLeft","M_ScleraRight","M_IrisLeft","M_IrisRight")])&side; E=nd.binary_opening(E); ys,xs=np.where(E); x0,x1=xs.min(),xs.max()
    outer,inner=CO[sg]; tx=lambda i:(L[i,0]-L[outer,0])/(L[inner,0]-L[outer,0])
    for ids,up in((UP[sg],1),(LO[sg],0)):
        for i in ids:
            t=np.clip(tx(i),.03,.97); x=int(round((x0 if sg<0 else x1)+t*((x1-x0) if sg<0 else (x0-x1)))); c=np.flatnonzero(E[:,x]); y=c.min()-1 if up else c.max()+1
            while mm[y,x]!=mats.index("M_Face"): y+=-1 if up else 1
            et.append(T1[I1[y,x]]); eb.append(B1[y,x]); ed.append(i)
    for i,x in((outer,x0 if sg<0 else x1),(inner,x1 if sg<0 else x0)):
        y=int(np.median(ys[xs==x])); x+=(-1 if x==x0 else 1)
        while mm[y,x]!=mats.index("M_Face"): x+=-1 if x<(x0+x1)/2 else 1
        et.append(T1[I1[y,x]]); eb.append(B1[y,x]); ed.append(i)
eyes=set(sum(UP.values(),[])+sum(LO.values(),[])+[a for c in CO.values() for a in c]); around={v for v in range(468)}                              # inner ring of lid landmarks lies on lashes; the contour above replaces it
ring={130,25,110,24,23,22,26,112,243,190,56,28,27,29,30,247,359,255,339,254,253,252,256,341,463,414,286,258,257,259,260,467}
use=[i for i in np.flatnonzero(ok[:468]) if i not in eyes and i not in ring]; oval=[10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109]; nos={20,60,75,59,235,166,79,239,238,241,125,19,94,141,242,97,326,370,462,461,458,459,309,392,289,290,305,455,250,354,274,44,45,1,237,218,115,220,134,131,45,51,281,275,440,344,438,457,328,99,240,460,219,439,218,3,248,456,236,198,209,49,129,102,358,279,331,294,64,360,420,429,363,399,412,343,277,343,437,217,174,196,419,122,351}-{1,64,294}; use=[i for i in use if i not in nos and (i not in oval or i in(152,))]
TT=np.concatenate([tri[use],np.array(et)]); BB=np.concatenate([bar[use],np.array(eb)]); tg=np.concatenate([L[use,:2],L[ed,:2]]); w=np.r_[np.ones(len(use)),np.full(len(ed),3.)]
# similarity and identity
coef=np.zeros(len(I)); sc=.02; rot=np.zeros(3); tr=np.zeros(3); from scipy.spatial.transform import Rotation as Ro
s2=pt(n0,TT,BB); IS=np.stack([pt(x,TT,BB) for x in I]); y0=float(np.nanmedian(at(L[[1,4,5,195,197,6,152,200,50,280],:2]))); from scipy.optimize import least_squares
sig=np.array([np.sqrt((x[:9409]**2).sum(1).mean()) for x in I]); 
DEP=[j for j,i in enumerate(use) if i in(151,9,8,10,108,337,69,299,6,197,195,5,4,1,50,280,205,425,101,330,36,266,187,411,0,17,18,200,199,175,152,164,167,393)]; gd=at(tg[DEP]); print('depth points',len(DEP))
def shape(p): return (s2+np.tensordot(p[7:]/sig,IS,1)*.35)@Ro.from_rotvec(p[1:4]).as_matrix().T*p[0]*.01+p[4:7]
def res(p):
    q=proj(shape(p)); r=((q[:,:2]-tg)*w[:,None]).ravel()/R*100; return np.r_[r,p[7:]*.12,np.clip((shape(p)[DEP,1]-gd)*150,-4,4)]
o=least_squares(res,np.r_[1.,np.zeros(3),0,y0+.1,.15,np.zeros(len(I))],method="trf"); p=o.x; q=proj(shape(p)); print("scale",p[0]*.01,"rot",np.degrees(p[1:4]).round(1),"px error",np.abs(q[:,:2]-tg).mean().round(2),"of face",np.ptp(L[:,1]).round())
Rm=Ro.from_rotvec(p[1:4]).as_matrix(); lin=lambda v: v@Rm.T*p[0]*.01; v1=lin(n0+np.tensordot(p[7:]/sig,I,1)*.35)+p[4:7]
# depth first (smooth correction), then the exact picture position
def corr_depth(v):
    f=IDX["face"]; q=proj(v[f]); N=np.zeros_like(v); t=T[M==mats.index("M_Face")]; c=np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]); [np.add.at(N,t[:,j],c) for j in range(3)]; N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12; fr=N[f][:,1]<-.45; g=at(q); d=g-v[f][:,1]
    ex=np.zeros(len(f),bool)
    for sg in(-1,1):
        c=L[[a for a in CO[sg]],:2].mean(0); wd=abs(L[CO[sg][0],0]-L[CO[sg][1],0]); ex|=(np.abs(q[:,0]-c[0])<wd*.80)&(q[:,1]-c[1]<wd*.42)&(q[:,1]-c[1]>-wd*.95)
    lp=L[LIPS,:2]; ex|=(np.abs(q[:,1]-lp[:,1].mean())<6)&(q[:,0]>lp[:,0].min())&(q[:,0]<lp[:,0].max())
    top=q[:,1]>L[10,1]-20; rim_=nd.distance_transform_edt(~((nd.maximum_filter(np.nan_to_num(depth,nan=9),5)-nd.minimum_filter(np.nan_to_num(depth,nan=9),5))>.02)); far=nd.map_coordinates(rim_,[q[:,1]/2,q[:,0]/2],order=0)>7; good=fr&~ex&far&(np.abs(d)<.03)&top; md=np.median(d[good]); good&=np.abs(d-md)<.02
    for _ in range(3):
        j=np.flatnonzero(good); j=j[::max(1,len(j)//900)]; r=RBFInterpolator(q[j,:2]/R,d[j],smoothing=3e-3,kernel="thin_plate_spline",degree=1); e=d-r(q[:,:2]/R); good=fr&~ex&far&top&(np.abs(e)<.004)
    print("depth correction",np.abs(d[good]).mean().round(4),"rest",np.abs(e[good]).mean().round(5),"points",good.sum()); return r
LIPS=[78,191,80,81,82,13,312,311,310,415,308,324,318,402,317,14,87,178,88,95]
for it in range(3):
    r=corr_depth(v1); u=proj(v1); d=r(np.clip(u[:,:2]/R,L[:,:2].min(0)/R+[.004,.03],L[:,:2].max(0)/R-[.004,.012])); v1=back(u[:,:2],v1[:,1]+d)
    a=pt(v1,TT,BB); b=back(tg,a[:,1]); W=RBFInterpolator(a[:,[0,2]],(b-a)[:,[0,2]],smoothing=3e-6,kernel="thin_plate_spline",degree=1); dv=W(v1[:,[0,2]]); v1[:,0]+=dv[:,0]; v1[:,2]+=dv[:,1]; print("warp",np.abs(dv).mean().round(5),"px",np.abs(proj(pt(v1,TT,BB))[:,:2]-tg).mean().round(2))
r=corr_depth(v1); u=proj(v1); v1=back(u[:,:2],v1[:,1]+r(np.clip(u[:,:2]/R,L[:,:2].min(0)/R+[.004,.03],L[:,:2].max(0)/R-[.004,.012])))
# eyeballs stay round
info={}
for sg,s_,i_ in((1,"sclL","irL"),(-1,"sclR","irR")):
    j=np.r_[IDX[s_],IDX[i_]]; c0=n0[IDX[s_]].mean(0); 
    r0=np.linalg.norm(n0[IDX[s_]]-c0,axis=1).mean(); a,b=[pt(v1,np.array([et[ed.index(x)]]),np.array([eb[ed.index(x)]]))[0] for x in CO[sg]]; a0,b0=[pt(n0,np.array([et[ed.index(x)]]),np.array([eb[ed.index(x)]]))[0] for x in CO[sg]]; k=np.linalg.norm(a-b)/np.linalg.norm(a0-b0); ir=L[468:473] if L[468:473,0].mean()*1. and np.sign(L[468:473,0].mean()-L[1,0])==sg else L[473:478]
    cir=back(ir[:1,:2],np.array([(a+b)[1]/2]))[0]; rad=k*r0; con=[pt(v1,np.array([et[ed.index(x)]]),np.array([eb[ed.index(x)]]))[0] for x in UP[sg]+LO[sg]]; con=np.array(con); mid=np.array([(a[0]+b[0])/2,0,(a[2]+b[2])/2]); cy=np.percentile([p_[1]+math.sqrt(max(1e-9,(rad*1.02)**2-(p_[0]-mid[0])**2-(p_[2]-mid[2])**2)) for p_ in con],80); ce=np.array([mid[0],cy,mid[2]]); v1[j]=(n0[j]-c0)*k+ce
    pr=np.linalg.norm(proj(back(ir[:,:2],np.zeros(5)))[1:,:2]-ir[0,:2],axis=1).mean(); irad=pr/R; print("eye",sg,"scale",k.round(5),"radius",rad.round(4),"centre",ce.round(3),"iris at",cir.round(3),"iris radius",round(irad,4),"template iris",(np.ptp(n0[IDX[i_]][:,0])/2*k).round(4)); info[f"eye{sg}"]=np.r_[ce,rad,cir,irad]
np.savez(f"out/fit_{NAME}.npz",v=v1,lin=Rm.T*p[0]*.01,**info)
# check: contour over the design, and the shaded template
u=proj(v1); im=Image.open(f"in/{NAME}_design.png").convert("RGB"); D2,I2,B2=raster(np.c_[u[:,:2]/2,u[:,2]],T1,R//2,R//2); from PIL import ImageDraw
FN=np.cross(v1[T1[:,1]]-v1[T1[:,0]],v1[T1[:,2]]-v1[T1[:,0]]); FN/=np.linalg.norm(FN,axis=1,keepdims=True)+1e-12; h=I2>=0; A=np.full((R//2,R//2,3),200,np.uint8); sh=(.4+.6*np.clip(FN[I2[h]]@np.array([.3,-.85,.4]),0,1)); col=np.array([[235,190,170]]*len(mats),float); 
for a_,c_ in dict(M_IrisLeft=(60,40,30),M_IrisRight=(60,40,30),M_ScleraLeft=(240,240,240),M_ScleraRight=(240,240,240)).items(): col[mats.index(a_)]=c_
A[h]=(col[M1[I2[h]]]*sh[:,None]).astype(np.uint8); des=np.array(im.resize((R//2,R//2))); ed_=nd.sobel((h*1.+(np.where(h,M1[I2],-1))*3.),0)**2+nd.sobel((h*1.+(np.where(h,M1[I2],-1))*3.),1)**2>.1; ov=des.copy(); ov[ed_]=(0,255,0); bx=(int(L[:,0].min()/2)-30,int(L[:,1].min()/2)-30,int(L[:,0].max()/2)+30,int(L[:,1].max()/2)+30)
O=Image.new("RGB",(2100,800)); [O.paste(Image.fromarray(x).crop(bx).resize((700,800)),(700*j,0)) for j,x in enumerate((des,ov,A))]; O.save(f"out/fit_{NAME}.jpg",quality=92)
