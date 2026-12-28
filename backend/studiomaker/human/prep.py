"""Join the fitted talking face to the generated figure: asset_<name>.npz for Blender."""
import sys,math,io,numpy as np,trimesh; from PIL import Image,ImageDraw; from ras import *; from scipy.spatial import cKDTree; import scipy.ndimage as nd
NAME,GLB=sys.argv[1:3]; DIST=.5/math.tan(.1); R=2048; Z=np.load(__import__("os").path.dirname(__file__)+"/ict.npz"); mats=list(Z["mats"]); FT=np.load(f"out/fit_{NAME}.npz"); L=np.load(f"out/lm_{NAME}.npy"); v1=FT["v"]; B=lambda v: np.stack([v[...,0],-v[...,2],v[...,1]],-1); n0=B(Z["n"]).astype(float); E=B(Z["E"]).astype(float); ex=list(Z["ex"])
def proj(p): k=DIST/(DIST+p[...,1]); return np.stack([(.5+p[...,0]*k)*R,(.5-p[...,2]*k)*R,DIST+p[...,1]],-1)
# ---- smooth ripples of the fit where the face has no features, seat the eyeballs behind the lids, close the lips
from scipy.sparse import coo_matrix,diags
q0=proj(v1); TF=tris(Z["F"][:9230])[0]; ed=np.unique(np.sort(np.concatenate([TF[:,[0,1]],TF[:,[1,2]],TF[:,[0,2]]]),1),axis=0); LW=coo_matrix((np.ones(2*len(ed)),(np.r_[ed[:,0],ed[:,1]],np.r_[ed[:,1],ed[:,0]])),shape=(9409,)*2).tocsr(); LW=diags(1/np.asarray(LW.sum(1)).ravel())@LW
soft=np.ones(9409)
for o,i in((33,133),(263,362)):
    w=abs(L[o,0]-L[i,0]); cx=(L[o,:2]+L[i,:2])/2; soft*=1-np.exp(-(((q0[:9409,0]-cx[0])/(w*.75))**2+((q0[:9409,1]-cx[1])/(w*.55))**2)**2)
mw=abs(L[61,0]-L[291,0]); mc=(L[61,:2]+L[291,:2])/2; soft*=1-np.exp(-(((q0[:9409,0]-mc[0])/(mw*.62))**2+((q0[:9409,1]-mc[1])/(mw*.36))**2)**2); nc_=L[4,:2]; soft*=1-np.exp(-(((q0[:9409,0]-nc_[0])/(mw*.42))**2+((q0[:9409,1]-nc_[1])/(mw*.40))**2)**2)
for _ in range(14): v1[:9409]+=soft[:,None]*.6*(LW@v1[:9409]-v1[:9409])
eyes_={}; EE=np.load(f"out/eyes_{NAME}.npz"); r_=.76*np.mean([abs(L[o,0]-L[i,0]) for o,i in((33,133),(263,362))])/R; N_=np.zeros((9409,3)); cr=np.cross(v1[TF[:,1]]-v1[TF[:,0]],v1[TF[:,2]]-v1[TF[:,0]]); [np.add.at(N_,TF[:,k],cr) for k in range(3)]; N_/=np.linalg.norm(N_,axis=1,keepdims=True)+1e-12
for nm,ci in(("eye1",EE["cl"]),("eye-1",EE["cr"])):
    k_=(DIST+FT[nm][1]-r_)/DIST; ce=np.array([(ci[0]/R-.5)*k_,0,(.5-ci[1]/R)*k_]); f_=np.arange(9409); d2=(v1[f_,0]-ce[0])**2+(v1[f_,2]-ce[2])**2; j=f_[(d2<(r_*.97)**2)]; j=j[N_[j,1]<-.12]; ce[1]=np.percentile(v1[j,1]+np.sqrt(r_**2-d2[j]),99.7)+.0010; ce[[0,2]]*=(DIST+ce[1]-r_)/DIST/k_; eyes_[nm]=np.r_[ce,r_,ce[0],ce[1]-r_,ce[2],EE["r"]/R*(DIST+ce[1]-r_)/DIST]; print("eyeball",nm,eyes_[nm].round(4))
# lips: what lies open between them at rest is closed towards the middle
Tm,Mm=tris(Z["F"],Z["M"]); sel=np.isin(Mm,[mats.index(x) for x in("M_Face","M_Teeth","M_GumsTongue")]); pm=proj(v1); x0,x1=L[78,0],L[308,0]; ym=L[[13,14],1].mean(); S_=6; bx=(x0-4,ym-24); pz=np.c_[(pm[:,0]-bx[0])*S_,(pm[:,1]-bx[1])*S_,pm[:,2]]; W_,H_=int((x1-x0+8)*S_),48*S_; _,Im,_=raster(pz,Tm[sel],W_,H_); mm_=np.where(Im>=0,Mm[sel][Im],-1); fi=mats.index("M_Face"); gapx,gu,gl=[],[],[]
sock=np.isin(Tm[sel],np.arange(11248,13294)).any(1); inner=(mm_!=fi)|np.where(Im>=0,sock[Im],False)
for x in range(4*S_,W_-4*S_,3):
    c_=np.flatnonzero(inner[:,x]); 
    if len(c_): gapx.append(x/S_+bx[0]); gu.append(c_.min()/S_+bx[1]); gl.append(c_.max()/S_+bx[1])
print("lip gap px",len(gapx),np.mean(np.array(gl)-np.array(gu)).round(2) if gapx else 0)
if gapx:
    gapx,gu,gl=map(np.array,(gapx,gu,gl)); mid=(gu+gl)/2; fx=lambda x,y: np.interp(x,gapx,y,left=0,right=0); up=np.interp(pm[:,0],gapx,gu); lo=np.interp(pm[:,0],gapx,gl); half=fx(pm[:,0],(gl-gu)/2+.5); near=np.exp(-((pm[:,0]-np.clip(pm[:,0],x0,x1))/8)**2); kk=(DIST+v1[:,1])/DIST/R
    isup=pm[:,1]<np.interp(pm[:,0],gapx,mid); dy=np.where(isup,half*np.exp(-np.clip(up-pm[:,1],0,None)**2/(2*14**2)),-half*np.exp(-np.clip(pm[:,1]-lo,0,None)**2/(2*14**2)))*near; m_=(np.arange(len(v1))<9409)|((np.arange(len(v1))>=11248)&(np.arange(len(v1))<13294)); dy*=m_*(np.abs(pm[:,1]-ym)<60); v1[:,2]-=dy*kk
# teeth and tongue stay rigid: placed by the corners of the mouth, upper edge of the bite just under the upper lip
lm=Z["lm68"]; c0=n0[[lm[48],lm[54]]].mean(0); mid_=back1=None; kz=(DIST+v1[lm[48],1])/DIST; mk=np.linalg.norm(v1[lm[48]]-v1[lm[54]])/np.linalg.norm(n0[lm[48]]-n0[lm[54]]); c1=v1[[lm[48],lm[54]]].mean(0); lin_=FT["lin"].T; lin_=lin_/np.linalg.norm(lin_[:,0])*mk*1.02; j=np.arange(14062,21451); v1[j]=(n0[j]-c0)@lin_.T+c1; ue=v1[18067:18219]; print("mouth scale",mk.round(5),"bite",(ue[:,2].min()-c1[2]).round(4),"front",(ue[:,1].min()-v1[lm[51],1]).round(4)); v1[j,2]+=.0030-(ue[:,2].min()-c1[2])-.0035; v1[j,1]+=.0045-(ue[:,1].min()-v1[lm[62],1])
# ---- expressions, carried over with the local stretch of the fit
use=np.unique(np.concatenate([Z["F"][np.isin(Z["M"],[mats.index(x) for x in("M_Face","M_EyeLashes","M_GumsTongue","M_Teeth")])].ravel(),np.arange(11248,14062)])); use=use[use>=0]; hard=np.isin(use,np.unique(Z["F"][np.isin(Z["M"],[mats.index("M_GumsTongue"),mats.index("M_Teeth")])]))
f=use[use<9409]; K=cKDTree(n0[f]); lin=FT["lin"].T; A=np.repeat(lin[None],len(n0),0); src=use[~hard]; _,nb=K.query(n0[src],k=90); X=n0[f][nb]; Y=v1[f][nb]; X=X-X.mean(1,keepdims=True); Y=Y-Y.mean(1,keepdims=True); reg=1.2
XtX=np.einsum("nki,nkj->nij",X,X); XtY=np.einsum("nki,nkj->nij",X,Y); A[src]=np.transpose(np.linalg.solve(XtX+reg*np.eye(3),XtY+reg*lin.T),(0,2,1)); print("stretch",np.linalg.norm(A[src],axis=(1,2)).min().round(4),np.linalg.norm(A[src],axis=(1,2)).max().round(4),"plain",np.linalg.norm(lin).round(4))
E2=np.einsum("nij,enj->eni",A,E)
lids=None
# ---- which quads of the template are shown
q=proj(v1); ov=[10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109]; P=L[ov,:2]; c=P.mean(0)
def region(k,down=0,up=0):
    im=Image.new("L",(R,R)); p=c+(P-c)*k; p[:,1]+=np.where(P[:,1]>c[1],down,0); p[:,1]-=np.where(P[:,1]<L[6,1]-60,up,0); ImageDraw.Draw(im).polygon([tuple(x) for x in p],fill=1); return np.array(im)>0
big,small=region(1.0,14,24),region(.86,0); dist=nd.distance_transform_edt(big)
val=lambda a,q: a[np.clip(q[:,1].astype(int),0,R-1),np.clip(q[:,0].astype(int),0,R-1)]
face=np.arange(len(v1))<9409; chin=v1[(np.abs(q[:,:2]-L[152,:2]).sum(1)).argmin()]; inside=val(big,q)&(q[:,2]-DIST<v1[f][:,1].min()+.13); showq=(np.isin(Z["M"],[mats.index("M_Face")])&inside[Z["F"][:,:3]].all(1)&inside[Z["F"][:,3]])
v2=v1.copy()                                                # its border is laid on the figure's skin below
rim=np.zeros(len(v1))
keepq=showq|np.isin(Z["M"],[mats.index(x) for x in("M_EyeLashes","M_GumsTongue","M_Teeth")])|((np.arange(len(Z["F"]))>=11144)&(np.arange(len(Z["F"]))<14034))
Q=Z["F"][keepq]; QM=Z["M"][keepq].copy(); QM[(Q[:,0]>=11248)&(Q[:,0]<13294)]=50; QM[(Q[:,0]>=13294)&(Q[:,0]<14062)]=51; ids=np.unique(Q[Q>=0]); new=np.full(len(v1)+1,-1); new[ids]=np.arange(len(ids)); Q=new[Q]
# ---- the figure without the part that the template replaces
m=trimesh.load(GLB,process=False,force="mesh"); g=np.asarray(m.vertices); g=np.stack([-g[:,0],g[:,2],g[:,1]],1); uv=np.asarray(m.visual.uv); G=np.asarray(m.faces); u,inv=np.unique(np.round(g,6),axis=0,return_inverse=True); inv=inv.ravel(); G1=inv[G]; g1=u; mat=m.visual.material
tex=mat.baseColorTexture.convert("RGB"); tex.save(f"out/{NAME}_base.png"); mat.metallicRoughnessTexture.convert("RGB").save(f"out/{NAME}_mr.png"); ta=np.array(tex); col=np.zeros((len(g1),3)); col[inv]=ta[np.clip(((1-uv[:,1])*ta.shape[0]).astype(int),0,ta.shape[0]-1),np.clip((uv[:,0]*ta.shape[1]).astype(int),0,ta.shape[1]-1)]/255.; lum=col@[.3,.6,.1]
# parts that float beside the figure
e=np.concatenate([G1[:,[0,1]],G1[:,[1,2]]]); from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components; nc,lab=connected_components(coo_matrix((np.ones(len(e)),(e[:,0],e[:,1])),shape=(len(g1),)*2),directed=False); cnt=np.bincount(lab); main=cnt.argmax(); T0=cKDTree(g1[lab==main][::5]); bad=np.zeros(len(g1),bool)
for k in np.flatnonzero(cnt<len(g1)*.02):
    j=np.flatnonzero(lab==k); 
    if T0.query(g1[j[::max(1,len(j)//12)]])[0].min()>.012: bad[j]=True
gq=proj(g1); Dt,It,_=raster(np.c_[q[:,:2]/2,q[:,2]],tris(Z["F"][showq])[0],R//2,R//2); td=np.where(Dt<1e8,Dt,np.nan); fill=nd.distance_transform_edt(np.isnan(td),return_distances=False,return_indices=True); td=td[fill[0],fill[1]]; d=gq[:,2]-val(np.kron(td,np.ones((2,2))),gq)          # in front of the template: negative
eye=np.zeros(len(g1),bool)
for o,i in((33,133),(263,362)):
    w=abs(L[o,0]-L[i,0]); cx=(L[o,:2]+L[i,:2])/2; eye|=(np.abs(gq[:,0]-cx[0])<w*.95)&(gq[:,1]-cx[1]<w*.45)&(gq[:,1]-cx[1]>-w*1.0)
FQ=Z["F"][showq]; ee=np.sort(np.concatenate([np.stack([FQ[:,i],FQ[:,(i+1)%4]],1) for i in range(4)]),1); u_,c_=np.unique(ee,axis=0,return_counts=True); bd=np.unique(u_[c_==1]); shown=np.unique(FQ); far_=np.linalg.norm(v1[bd][:,[0,2]]-np.array([c1[0],c1[2]]),axis=1); oke=np.ones(len(bd),bool); [oke.__iand__(np.linalg.norm((v1[bd]-np.array(x_))[:,[0,2]],axis=1)>r_) for x_,r_ in((eyes_['eye1'][:3],.036),(eyes_['eye-1'][:3],.036),(c1,.045))]; nr_=np.linalg.norm(proj(v1[bd])[:,:2]-L[2,:2],axis=1)>45; outer=bd[oke&nr_]; dE=np.full(len(v1),9.); dE[shown]=cKDTree(v1[outer])      .query(v1[shown])[0]; print("border",len(bd),"outer",len(outer))
TF0=tris(Z["F"][:9230])[0]; TN0=np.zeros((9409,3)); cr=np.cross(v1[TF0[:,1]]-v1[TF0[:,0]],v1[TF0[:,2]]-v1[TF0[:,0]]); [np.add.at(TN0,TF0[:,k],cr) for k in range(3)]; TN0/=np.linalg.norm(TN0,axis=1,keepdims=True)+1e-12; V_=np.array([0,-DIST,0])-v1[:9409]; V_/=np.linalg.norm(V_,axis=1,keepdims=True); turn=(TN0*V_).sum(1)
for _ in range(6): turn=.5*turn+.5*(LW@turn)
_,i0=cKDTree(v1[:9409]).query(g1); open_=turn[i0]>.60; hair=(lum<.19)&~eye; mid_reg=region(.60,0)&(np.arange(R)[:,None]>L[6,1]); r=val(small,gq)&(open_|eye|val(mid_reg,gq)); cut=r&(d>-.012)&(d<.045)&~hair; cut|=r&eye&(d>-.03)&(d<.05); cut|=r&(np.abs(d)<.006)&~hair; cut&=dE[i0]>.033; cut|=bad
flat=eye&~cut&(d<.0035)&(d>-.02)&(dE[i0]>.008)&(dE[i0]<9); g1=g1.copy(); g1[flat,1]+=.0035-d[flat]; print('flattened',int(flat.sum()))
fc=cut[G1].any(1); G2,UV=G1[~fc],np.stack([uv[G[:,k]] for k in range(3)],1)[~fc]; ids2=np.unique(G2); nw=np.full(len(g1),-1); nw[ids2]=np.arange(len(ids2)); G2=nw[G2]; g2=g1[ids2]; print("figure",len(g1),"->",len(g2),"face",len(ids))
# ---- the border of the new face: laid on the figure's skin, a little above it, and faded out; the skin round it follows the mouth
skin=(lum>.16)&~bad; GN=np.zeros_like(g1); cr=np.cross(g1[G1[:,1]]-g1[G1[:,0]],g1[G1[:,2]]-g1[G1[:,0]]); [np.add.at(GN,G1[:,k],cr) for k in range(3)]; GN/=np.linalg.norm(GN,axis=1,keepdims=True)+1e-12; TN=np.zeros((len(v1),3)); TF_=tris(Z["F"][:9230])[0]; cr=np.cross(v1[TF_[:,1]]-v1[TF_[:,0]],v1[TF_[:,2]]-v1[TF_[:,0]]); [np.add.at(TN,TF_[:,k],cr) for k in range(3)]; TN/=np.linalg.norm(TN,axis=1,keepdims=True)+1e-12
keepv=np.zeros(len(g1),bool); keepv[ids2]=True; nearball=np.zeros(len(g1),bool); [nearball.__ior__(np.linalg.norm((g1-eyes_[k_][:3])[:,[0,2]],axis=1)<.042) for k_ in eyes_]; ks=skin&~val(mid_reg,gq)&~nearball; KG=cKDTree(g1[ks]); gi=np.flatnonzero(ks); qs_=proj(v1[shown]); ey_=np.zeros(len(shown),bool); [ey_.__ior__(np.linalg.norm((v1[shown]-eyes_[k_][:3])[:,[0,2]],axis=1)<.040) for k_ in eyes_]; near_=shown[~val(region(.66,0)&(np.arange(R)[:,None]>L[197,1]),qs_)&~ey_]; dd,ii=KG.query(v1[near_],k=8); ii=gi[ii]; same=(GN[ii]*TN[near_][:,None]).sum(-1)>.4; wt=np.where(same,1/(dd+1e-4)**2,0); okk=(wt.sum(1)>0)&(np.where(same,dd,9).min(1)<.012); wt/=wt.sum(1,keepdims=True)+1e-12; tgt=(g1[ii]*wt[...,None]).sum(1)+TN[near_]*(.0002+.0014*np.clip((dE[near_]-.004)/.02,0,1))[:,None]; off_=np.where(okk[:,None],(((tgt-v1[near_])*TN[near_]).sum(1,keepdims=True))*TN[near_],0)
ow=np.zeros((9409,3)); has=np.zeros(9409); ow[near_]=off_; has[near_]=okk; w0=has.copy()
for _ in range(3): w0=np.maximum(w0,LW@w0)
hard=has>0
for _ in range(40):                                             # full where the figure's skin lies beneath, running out inwards
    ow=np.where(hard[:,None],ow,LW@ow)
for _ in range(3): ow=.5*ow+.5*(LW@ow)
v2[:9409]+=ow; print("laid on",int(hard.sum()),"of",len(shown))
v2[:9409]+=TN[:9409]*(np.where(hard,.0004,0)*np.clip((dE[:9409]-.004)/.02,0,1))[:,None]
fade=np.clip((dE-.0015)/.026,0,1); fade=np.where(dE>8,1,fade*fade*(3-2*fade)); tq=np.clip((turn-.36)/.26,0,1); fz=tq*tq*(3-2*tq); inn=nd.gaussian_filter(region(.66,0)*1.,14); qz=proj(v1[:9409]); fz=np.maximum(fz,np.where(TN[:9409,1]<.3,np.clip(val(inn,qz)*1.6-.3,0,1),0)); fade[:9409]*=fz; print("moved",np.abs(ow[near_]).max().round(4))
# expressions of the figure's own skin around it
mv=[i for i,e_ in enumerate(ex) if e_.startswith(("jaw","mouth","cheek"))]; kt=cKDTree(v1[:9409]); cand=np.flatnonzero(skin&(np.abs(gq[:,0]-c[0])<330)&(g1[:,2]<eyes_["eye1"][2])); d_,i_=kt.query(g1[cand],k=6); wq=1/(d_+1e-3)**2; wq/=wq.sum(1,keepdims=True); fall=np.clip(1-(d_[:,0]-.012)/.02,0,1); BE=np.einsum("enki,nk->eni",E2[mv][:,i_],wq)*fall[None,:,None]; big_=np.abs(BE).max((0,2))>2e-4; cand,BE=cand[big_],BE[:,big_]; print("skin that follows",len(cand))
# ---- weight of the design picture per vertex, and of the head's movement
depth=np.load(f"out/depth_{NAME}.npy"); N=np.zeros_like(g1); cr=np.cross(g1[G1[:,1]]-g1[G1[:,0]],g1[G1[:,2]]-g1[G1[:,0]]); [np.add.at(N,G1[:,k],cr) for k in range(3)]; N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12
V=np.array([0,-DIST,0])-g1; V/=np.linalg.norm(V,axis=1,keepdims=True); fr=(N*V).sum(1); w=np.clip((fr-.30)/.35,0,1); w=w*w*(3-2*w); vis=gq[:,2]-DIST-val(np.kron(np.nan_to_num(depth,nan=9),np.ones((2,2))),gq)<.022; w*=vis
from scipy.sparse import diags; W=coo_matrix((np.ones(2*len(e)),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),shape=(len(g1),)*2).tocsr(); W=W+diags(np.ones(len(g1))); W=diags(1/np.asarray(W.sum(1)).ravel())@W
w=np.where(val(region(1.04,4,24),gq)&(turn[i0]>.45)&(((d>-.004)&(d<.02))|flat)&(~hair|(((np.abs(d)<.0045)|flat)&(gq[:,1]>L[[105,334],1].min()-28)&(gq[:,1]<L[4,1]))),1,w)          # under the thin border both layers show the same picture
for _ in range(6): w=W@w
zc=chin[2]; coll=zc-.085; t=np.clip((g1[:,2]-coll)/(zc+.01-coll),0,1); head=t*t*(3-2*t); hr=(lum<.16)&(np.abs(g1[:,0])<.24)&(g1[:,1]>-.03)&(g1[:,2]>-.33); hw=np.clip(.25+.75*(g1[:,2]+.30)/(zc+.30),.25,1); head=np.where(hr,np.maximum(head,hw),head)
for _ in range(25): head=W@head
LQ=Z["FT"][keepq]; fuv=np.zeros((len(LQ),4,2)); fkind=np.zeros(len(LQ)); lq=np.flatnonzero(Z["M"][keepq]==mats.index("M_EyeLashes")); Tt=Z["T"]; Fk=Z["F"][keepq]
from scipy.sparse import coo_matrix as cm; ee=np.concatenate([np.stack([Fk[lq][:,i],Fk[lq][:,(i+1)%4]],1) for i in range(4)]); _,lb=connected_components(cm((np.ones(len(ee)),(ee[:,0],ee[:,1])),shape=(len(v1),)*2))
for k in np.unique(lb[Fk[lq]]):
    j=lq[lb[Fk[lq][:,0]]==k]; t_=Tt[LQ[j]]; a_,b_=t_.reshape(-1,2).min(0),t_.reshape(-1,2).max(0); t_=(t_-a_)/(b_-a_); vv=Fk[j].ravel(); tv=t_.reshape(-1,2)
    if v1[vv[tv[:,1]<.05],1].mean()<v1[vv[tv[:,1]>.95],1].mean(): t_[...,1]=1-t_[...,1]        # 0 at the lid, 1 at the tips, which reach forward
    ey=eyes_["eye1"] if v1[vv,0].mean()>L[1,0]/R-.5 else eyes_["eye-1"]; fuv[j]=t_; fkind[j]=1 if v1[vv,2].mean()>ey[2] else 2
print("lashes up",(fkind==1).sum(),"low",(fkind==2).sum())
al=lambda p: np.stack([.5+p[:,0]*DIST/(DIST+p[:,1]),.5+p[:,2]*DIST/(DIST+p[:,1])],1)
nq=proj(v2[:9409]); nv=TN[:9409]; hol=np.zeros(len(v1))
for l_,s_ in((98,-1),(327,1)):
    cn=L[l_,:2]*.50+L[2,:2]*.50+np.array([0,-1.5]); hol[:9409]=np.maximum(hol[:9409],np.exp(-(((nq[:,0]-cn[0])/19)**2+((nq[:,1]-cn[1])/12)**2)**2))
hol[:9409]*=(nv[:,1]>-.75)
np.savez(f"out/asset_{NAME}.npz",v=g2.astype(np.float32),f=G2.astype(np.int32),uv=np.stack([UV[...,0],UV[...,1]],-1).astype(np.float32),w=w[ids2].astype(np.float32),head=head[ids2].astype(np.float32),duv=al(g2).astype(np.float32),
 fv=v2[ids].astype(np.float32),fq=Q.astype(np.int32),fm=QM.astype(np.int32),fduv=al(v2[ids]).astype(np.float32),fe=E2[:,ids].astype(np.float32),ex=np.array(ex),mats=np.array(mats),eyeL=eyes_["eye1"],eyeR=eyes_["eye-1"],fuv=fuv.astype(np.float32),fkind=fkind.astype(np.int32),mouth=c1,chin=chin,rim=rim[ids].astype(np.float32),nostril=hol[ids].astype(np.float32),fade=fade[ids].astype(np.float32),lip=np.exp(-((v1[ids,0]-c1[0])/.034)**4-((v1[ids,2]-c1[2])/.026)**4).astype(np.float32),bi=nw[cand][nw[cand]>=0].astype(np.int32),be=BE[:,nw[cand]>=0].astype(np.float32),bx=np.array([ex[i] for i in mv]),box=np.load("out/facebox.npy")/R)
