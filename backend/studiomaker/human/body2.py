"""One figure from two models: the body of the full-length one, head and hair of the close one. hero_<name>.npz"""
import math,numpy as np,trimesh; from PIL import Image; from scipy.spatial import cKDTree; from scipy.sparse import coo_matrix,diags; from scipy.sparse.csgraph import connected_components
_F=np.array(Image.open("in/hface_skin.png").convert("RGB").resize((2048,2048)))/255.; _L=np.load("out/lm_hface.npy"); FACE=np.median(np.concatenate([_F[int(_L[i,1])-14:int(_L[i,1])+15,int(_L[i,0])-14:int(_L[i,0])+15].reshape(-1,3) for i in(50,280)]),0)
def like_skin(q):          # by hue and strength of colour, as in her own face: yellow, orange or brown clothes are no skin
    r,g,b=q[:,0],q[:,1],q[:,2]; return ((r-g)>.85*(g-b)+.01)&((r-b)<np.maximum(.52,(FACE[0]-FACE[2])/FACE[0]*1.9)*r)&(g>b-.03)
print("skin of the face",FACE.round(2))
S0=lambda x: x*x*(3-2*x)
R=2048; DIST=.5/math.tan(.1); A=dict(np.load("out/asset_hface.npz")); HS=dict(np.load("out/strands_hface.npz")); L=np.load("out/lm_hfull.npy"); J=np.load("out/pose_hfull.npy"); front,back=np.load("out/front_hfull.npy"),np.load("out/back_hfull.npy")
def lift(uv,y): k=(DIST+y)/DIST; return np.array([(uv[0]/R-.5)*k,y,(.5-uv[1]/R)*k])
fz=lambda u: np.nanmedian(front[int(u[1])-3:int(u[1])+4,int(u[0])-3:int(u[0])+4])
# ---- the close head in the size and place of the full one
src=np.array([A["eyeL"][4:7],A["eyeR"][4:7],A["mouth"],A["chin"]]); yf=np.median([fz(L[i]) for i in(6,197,195,50,280,205,425)]); dst=np.array([lift(L[473] if L[473,0]>L[468,0] else L[468],yf),lift(L[468] if L[473,0]>L[468,0] else L[473],yf),lift((L[61]+L[291])/2,yf),lift(L[152],yf)])
a,b=src[:,[0,2]],dst[:,[0,2]]; am,bm=a.mean(0),b.mean(0); s=np.sqrt(((b-bm)**2).sum()/((a-am)**2).sum()); print("scale of the head",s.round(4),"rest",np.abs((a-am)*s+bm-b).max().round(4)); g_=A["fv"]; nose=g_[np.abs(g_[:,0]-src[:2,0].mean())<.004]; ys=nose[np.abs(nose[:,2]-src[:2,2].mean())<.012][:,1].min(); T=np.array([bm[0]-am[0]*s,yf-ys*s-.0015,bm[1]-am[1]*s]); to=lambda p: p*s+T
print("face depth",yf.round(4),"shift",T.round(4))
# ---- classes of the close model
v=A["v"].astype(float); f=A["f"]; n=len(v); t=np.array(Image.open("out/hface_base.png").convert("RGB")); uv=A["uv"].reshape(-1,2); c=np.zeros((n,3)); k=f.ravel(); c[k]=t[np.clip(((1-uv[:,1])*t.shape[0]).astype(int),0,t.shape[0]-1),np.clip((uv[:,0]*t.shape[1]).astype(int),0,t.shape[1]-1)]/255.; lum=c@[.3,.59,.11]
skin=(c[:,0]>c[:,1]+.035)&(c[:,1]>c[:,2]-.02)&(c[:,0]-c[:,2]>.07)&(lum>.25)&like_skin(c); chin=A["chin"]; ex=(A["eyeL"][0]+A["eyeR"][0])/2; hairm=HS["mask"]>.35
rgb=c; tone=(c[:,0]>c[:,2]+.03)&(c[:,0]>c[:,1]+.015); clothn=~tone&~hairm&(v[:,2]<chin[2]+.075)&(v[:,1]>A["eyeL"][1]+.02)&(np.abs(v[:,0]-ex)<.13)&((lum>.21)|(c.max(1)-c.min(1)>.10)); keep=((v[:,2]>chin[2]-.012)&~clothn&~((v[:,2]<chin[2]+.035)&(v[:,1]>chin[1]+.075)))|hairm; D=coo_matrix((np.ones(6*len(f)),(np.r_[f[:,0],f[:,1],f[:,2],f[:,1],f[:,2],f[:,0]],np.r_[f[:,1],f[:,2],f[:,0],f[:,0],f[:,1],f[:,2]])),shape=(n,n)).tocsr(); D.data[:]=1; D=diags(1/np.maximum(np.asarray(D.sum(1)).ravel(),1))@D; q=keep.astype(float)
for _ in range(9): q=D@q
keep=q>.5
if "fly" in HS: keep&=~HS["fly"]
fk=keep[f].all(1); nc,lab=connected_components(coo_matrix((np.ones(3*fk.sum()),(f[fk][:,[0,1,2]].ravel(),f[fk][:,[1,2,0]].ravel())),shape=(n,n)),directed=False); cnt=np.bincount(lab); fk&=cnt[lab[f[:,0]]]>250; ids=np.unique(f[fk]); nw=np.full(n,-1); nw[ids]=np.arange(len(ids)); hv,hf=to(v[ids]),nw[f[fk]]; huv=A["uv"].reshape(-1,3,2)[fk]; print("head part",len(hv),"box",hv.min(0).round(3),hv.max(0).round(3))
zc=to(chin)[2]; skn=skin[ids]&~hairm[ids]; fade=np.ones(len(hv))
# ---- the body without its own head
m=trimesh.load("out/p1/hfull_1.glb",process=False,force="mesh"); g=np.asarray(m.vertices); g=np.stack([-g[:,0],g[:,2],g[:,1]],1); G=np.asarray(m.faces); U=np.asarray(m.visual.uv); u,inv=np.unique(np.round(g,6),axis=0,return_inverse=True); inv=inv.ravel(); G1=inv[G]; g1=u; mt=m.visual.material; tx=mt.baseColorTexture.convert("RGB"); tx.save("out/hfull_base.png"); mt.metallicRoughnessTexture.convert("RGB").save("out/hfull_mr.png"); ta=np.array(tx); C=np.zeros((len(g1),3)); C[inv]=ta[np.clip(((1-U[:,1])*ta.shape[0]).astype(int),0,ta.shape[0]-1),np.clip((U[:,0]*ta.shape[1]).astype(int),0,ta.shape[1]-1)]/255.; l2=C@[.3,.59,.11]; sk2=(C[:,0]>C[:,1]+.035)&(C[:,1]>C[:,2]-.03)&(C[:,0]-C[:,2]>.07)&(l2>.22)&like_skin(C); sat=C.max(1)-C.min(1)
j=lambda i: J[i,:2]; md=lambda i: lift(J[i,:2],(fz(J[i])+np.nanmedian(back[int(J[i,1])-3:int(J[i,1])+4,int(J[i,0])-3:int(J[i,0])+4]))/2)
P={"sh_l":md(11),"sh_r":md(12),"el_l":md(13),"el_r":md(14),"wr_l":md(15),"wr_r":md(16),"hip_l":md(23),"hip_r":md(24),"kn_l":md(25),"kn_r":md(26),"an_l":md(27),"an_r":md(28)}
for q_ in("hip","kn"): 
    for s_ in "lr": P[f"{q_}_{s_}"][1]=-.030 if q_=="hip" else -.026
P["pelvis"]=(P["hip_l"]+P["hip_r"])/2+np.array([0,0,.012]); P["neck"]=np.array([dst[:2,0].mean(),(P["sh_l"][1]+P["sh_r"][1])/2+.002,zc-.022]); [print(k_,x.round(3)) for k_,x in P.items()]
wz=P["pelvis"][2]+.075; nx,ny,nz=np.abs(g1[:,0]-P["neck"][0]),g1[:,1]-P["neck"][1],g1[:,2]; teal=(C[:,2]>C[:,0]+.06)&(sat>.10); whitec=(sat<.12)&(l2>.42); collar=(teal|whitec)&(nz<zc+.034); hair2=(l2<.26)&~teal&(nz>wz)&((nz>zc-.075)|(ny>.012))&(nx<.095); cut=((nz>zc-.014)&(nx<.085)&~collar)|(hair2&~collar)|(nz>zc+.036)&(nx<.085); skinb=sk2&(nx<.06)&(nz>zc-.13)&(nz<zc-.004)&(ny<.03)
E1=np.concatenate([G1[:,[0,1]],G1[:,[1,2]],G1[:,[2,0]]]); W=coo_matrix((np.ones(2*len(E1)),(np.r_[E1[:,0],E1[:,1]],np.r_[E1[:,1],E1[:,0]])),shape=(len(g1),)*2).tocsr(); W.data[:]=1; W=diags(1/np.maximum(np.asarray(W.sum(1)).ravel(),1))@W; q=cut.astype(float)
for _ in range(12): q=W@q
q3=skinb.astype(float)
for _ in range(2): q3=W@q3
cut=(q>.5)|(q3>.45); ff=~cut[G1].any(1); nc,lab=connected_components(coo_matrix((np.ones(3*ff.sum()),(G1[ff][:,[0,1,2]].ravel(),G1[ff][:,[1,2,0]].ravel())),shape=(len(g1),)*2),directed=False); cnt=np.bincount(lab); ff&=cnt[lab[G1[:,0]]]>1500; i2=np.unique(G1[ff]); n2=np.full(len(g1),-1); n2[i2]=np.arange(len(i2)); bv,bf=g1[i2],n2[G1[ff]]; buv=np.stack([U[G[:,k_]] for k_ in range(3)],1)[ff]; bc,bl,bs=C[i2],l2[i2],sat[i2]; W2=W[i2][:,i2]; W2=diags(1/np.maximum(np.asarray(W2.sum(1)).ravel(),1e-9))@W2; print("body part",len(bv),"of",len(g1))
ee=np.sort(np.concatenate([bf[:,[0,1]],bf[:,[1,2]],bf[:,[2,0]]]),1); ue,ce=np.unique(ee,axis=0,return_counts=True); be_=ue[ce==1]; be_=be_[(np.abs(bv[be_[:,0],0]-P["neck"][0])<.10)&(bv[be_[:,0],2]>zc-.14)]; BE=coo_matrix((np.ones(2*len(be_)),(np.r_[be_[:,0],be_[:,1]],np.r_[be_[:,1],be_[:,0]])),shape=(len(bv),)*2).tocsr(); dg=np.asarray(BE.sum(1)).ravel(); on=dg>0; BE=diags(1/np.maximum(dg,1))@BE; b0_=bv.copy()      # the cut edge of the collar becomes a clean line
for _ in range(60): bv=np.where(on[:,None],.4*bv+.6*(BE@bv),bv)
mv_=bv-b0_; far=mv_.copy()
for _ in range(12): far=np.where(on[:,None],mv_,W2@far*.93)
bv=b0_+far; print("collar edge",on.sum(),"moved",np.linalg.norm(mv_,axis=1).max().round(4))
nc_9,lb_9=connected_components(coo_matrix((np.ones(3*len(bf)),(bf.ravel(),bf[:,[1,2,0]].ravel())),shape=(len(bv),)*2),directed=False)          # a lock left over from the other head behind the waist
for c_9 in np.unique(lb_9[bf[:,0]]):
    k9=lb_9==c_9
    away=k9.sum()<len(bv)*.08 and k9.sum()>20 and lb_9.size>0 and cKDTree(bv[lb_9==np.bincount(lb_9).argmax()]).query(bv[k9][::5])[0].min()>.022          # or anything that hangs in the air
    if away or (k9.sum()<2600 and bv[k9,1].min()>.040 and bv[k9,2].min()>.03): keep9=lb_9[bf[:,0]]!=c_9; print("lock removed",k9.sum()); bf=bf[keep9]; buv=buv[keep9]
hn=np.zeros_like(hv); cr=np.cross(hv[hf[:,1]]-hv[hf[:,0]],hv[hf[:,2]]-hv[hf[:,0]]); [np.add.at(hn,hf[:,k_],cr) for k_ in range(3)]; hn/=np.linalg.norm(hn,axis=1,keepdims=True)+1e-12; ee=np.sort(np.concatenate([hf[:,[0,1]],hf[:,[1,2]],hf[:,[2,0]]]),1); ue,ce=np.unique(ee,axis=0,return_counts=True); bd=np.unique(ue[ce==1]); hm_=HS["mask"][ids]>.35
fade=np.ones(len(hv))
bh=bd[hm_[bd]&(hv[bd,2]<zc-.02)]; dh=cKDTree(hv[bh]).query(hv)[0] if len(bh) else np.full(len(hv),9.); fade=np.where(hm_&(hv[:,2]<zc-.02),np.clip((dh-.001)/.030,0,1),fade)
# ---- the neck: one smooth surface r(angle, height) laid through the throat of the close model and the skin of the full one
from scipy.sparse import lil_matrix,identity,kron; from scipy.sparse.linalg import spsolve
NT,NZ=120,90; z0_,z1_=zc-.105,zc+.062; ax_=np.array([P["neck"][0],P["neck"][1]-.004]); th=np.linspace(-np.pi,np.pi,NT,endpoint=False); zg=np.linspace(z0_,z1_,NZ)
def cyl(p): d=p[:,:2]-ax_; return np.arctan2(d[:,0],-d[:,1]),np.hypot(d[:,0],d[:,1])
def cell(p): t_,r_=cyl(p); i_=np.round((t_+np.pi)/(2*np.pi)*NT).astype(int)%NT; k_=np.round((p[:,2]-z0_)/(z1_-z0_)*(NZ-1)).astype(int); return i_,k_,r_
cv=to(v); cn=np.zeros_like(cv); cr=np.cross(cv[f[:,1]]-cv[f[:,0]],cv[f[:,2]]-cv[f[:,0]]); [np.add.at(cn,f[:,k_],cr) for k_ in range(3)]; cn/=np.linalg.norm(cn,axis=1,keepdims=True)+1e-12; gn=np.zeros_like(g1); cr=np.cross(g1[G1[:,1]]-g1[G1[:,0]],g1[G1[:,2]]-g1[G1[:,0]]); [np.add.at(gn,G1[:,k_],cr) for k_ in range(3)]; gn/=np.linalg.norm(gn,axis=1,keepdims=True)+1e-12
rad=lambda p,n_: ((p[:,:2]-ax_)*n_[:,:2]).sum(1)/(np.linalg.norm(p[:,:2]-ax_,axis=1)+1e-9)
bf_=np.array(Image.open("in/hfull_design.png").convert("RGB"))/255.; k_=DIST/(DIST+g1[:,1]); pb=bf_[np.clip(((.5-g1[:,2]*k_)*len(bf_)).astype(int),0,len(bf_)-1),np.clip(((.5+g1[:,0]*k_)*len(bf_)).astype(int),0,len(bf_)-1)]
sa=skin&(cv[:,2]>zc-.075)&(cv[:,2]<zc+.05)&(rad(cv,cn)>.75)&(cyl(cv)[1]<.062)&(cv[:,1]>dst[3,1]+.022); sb=skinb&(rad(g1,gn)>.6)&(cyl(g1)[1]<.085)
rs=np.zeros((NT,NZ)); ws=np.zeros((NT,NZ)); cs=np.zeros((NT,NZ,3)); wc=np.zeros((NT,NZ))
for p_,c_,g_w in((cv[sa&(cv[:,2]>zc-.022)],c[sa&(cv[:,2]>zc-.022)],1.),(g1[sb],pb[sb],1.)):
    i_,k_,r_=cell(p_); ok_=(k_>=0)&(k_<NZ); i_,k_,r_,c_=i_[ok_],k_[ok_],r_[ok_],c_[ok_]; np.add.at(rs,(i_,k_),r_*g_w); np.add.at(ws,(i_,k_),g_w); lm=c_@[.3,.59,.11]; good=(lm>.45)&(c_[:,0]>c_[:,1]+.06)&like_skin(c_); np.add.at(cs,(i_[good],k_[good]),c_[good]); np.add.at(wc,(i_[good],k_[good]),1); print("neck data",len(r_),"r",np.percentile(r_,[5,50,95]).round(3),"colour",np.median(c_,0).round(2))
rc=np.full((NT,NZ),9.); i_,k_,r_=cell(bv[(np.abs(bv[:,0]-ax_[0])<.09)]); q_=(bv[(np.abs(bv[:,0]-ax_[0])<.09)]); isc=(teal|whitec)[i2][(np.abs(bv[:,0]-ax_[0])<.09)]; ok_=(k_>=0)&(k_<NZ)&isc; np.minimum.at(rc,(i_[ok_],k_[ok_]),r_[ok_])
from scipy.ndimage import minimum_filter; rc=minimum_filter(rc,(3,3),mode=("wrap","nearest"))
def lap(n_,wrap): 
    L_=diags([np.ones(n_-1),-2*np.ones(n_),np.ones(n_-1)],[-1,0,1]).tolil()
    if wrap: L_[0,n_-1]=L_[n_-1,0]=1
    else: L_[0,:]=0; L_[n_-1,:]=0
    return L_.tocsr()
LL=kron(lap(NT,True),identity(NZ))*3.+kron(identity(NT),lap(NZ,False))*1.; LL=LL.T@LL
def solve(val,wt,smooth,prior,pw): M_=diags(wt.ravel()+pw)+smooth*LL; return spsolve(M_.tocsc(),(val*wt+prior*pw).ravel()).reshape(NT,NZ)
wd=np.minimum(ws,3.); rd=rs/np.maximum(ws,1); base_r=np.median(rd[(ws>0)&(np.abs(zg[None]-zc)<.03)]) if ((ws>0)&(np.abs(zg[None]-zc)<.03)).any() else .045; nr=solve(rd,wd,25.,base_r,.003)
for _ in range(6): over=(nr>rc-.0022)&(ws==0); w_=np.where(over,30.,wd); nr=solve(np.where(over,rc-.0024,rd),w_,8.,base_r,.003)
k0_=int(np.searchsorted(zg,zc+.006)); u_t=np.clip((zg-zg[k0_])/(zg[-1]-zg[k0_]),0,1); nr=np.where(zg[None]>zg[k0_],np.minimum(nr,np.minimum(nr[:,k0_:k0_+1],base_r*1.25)*(1-.30*u_t[None])),nr)          # above the chin it runs up inside the head and never comes out behind the ears
cd=cs/np.maximum(wc,1)[...,None]; med=np.median(cd[wc>0],0); nc_=np.stack([solve(cd[...,k_],np.minimum(wc,2.),40.,med[k_],.01) for k_ in range(3)],-1); tone_=np.median(pb[sb&(pb[:,0]>pb[:,1]+.10)&(pb[:,0]>.6)&like_skin(pb)],0); nc_=np.clip(nc_,med*.8,med*1.15); nc_=.45*nc_+.55*tone_; print('skin tone in the picture',tone_.round(2)); print("neck radius",np.percentile(nr,[1,50,99]).round(3),"base",base_r.round(3),"colour",med.round(2))
tt,zz_=np.meshgrid(th,zg,indexing="ij"); nr2=nr+.0007; nv=np.stack([ax_[0]+nr2*np.sin(tt),ax_[1]-nr2*np.cos(tt),zz_],-1).reshape(-1,3); q_=lambda i_,k_: (i_%NT)*NZ+k_; nf_=[]
for i_ in range(NT):
    for k_ in range(NZ-1): a_,b_,c_,d_=q_(i_,k_),q_(i_+1,k_),q_(i_+1,k_+1),q_(i_,k_+1); nf_+=[(a_,b_,c_),(a_,c_,d_)]
top=np.ones_like(zz_); nr2=nr+.0007-.0024*S0(np.clip((zz_-(zc+.004))/.014,0,1)); nv=np.stack([ax_[0]+nr2*np.sin(tt),ax_[1]-nr2*np.cos(tt),zz_],-1).reshape(-1,3); na_=np.where(np.abs(tt)<.7,(zz_<zc+.012)*1.,top); kh=cKDTree(cv[sa] if sa.any() else cv); hd=A["head"][sa] if sa.any() else A["head"]; dd,ii=kh.query(nv,k=8); nh_=hd[ii].mean(1).reshape(NT,NZ); nh_=nh_*S0(np.clip((zz_-(zc-.085))/.07,0,1)); print("head weight on the neck by height",[(round(float(zg[k_]-zc),3),round(float(nh_[:,k_].mean()),2)) for k_ in range(0,NZ,12)])
na_=np.where((np.abs(tt)>.9)&(zz_<zc-.055),0.,na_)
from scipy.ndimage import map_coordinates
hs_=~hm_&(hv[:,2]>z0_)&(hv[:,2]<z1_); t_,r_=cyl(hv); np_=map_coordinates(np.concatenate([nr2,nr2[:1]],0),[(t_+np.pi)/(2*np.pi)*NT,np.clip((hv[:,2]-z0_)/(z1_-z0_)*(NZ-1),0,NZ-1)],order=1); fadein=np.clip((zc+.024-hv[:,2])/.012,0,1); gap=np.where(hs_&(rad(hv,hn)>.35)&(r_<np_+np.where(hv[:,2]<zc+.004,.014,.0065))&(np.abs(t_)>.45),np.maximum(r_-(np_-.0012),0)*fadein,0)
hv[:,:2]-=(hv[:,:2]-ax_)*(gap/np.maximum(r_,1e-6))[:,None]; print("old throat pressed under the neck",(gap>0).sum(),gap.max().round(4))
old=(HS["mask"][ids]<.5)&(hv[:,2]<zc+.011)&(hv[:,2]>z0_)&(np.abs(t_)>.40)&(r_<np_+.016)&(hv[:,1]>dst[3,1]+.018); kk=~old[hf].any(1); print("old throat faces away",(~kk).sum()); hf=hf[kk]; huv=huv[kk]
e2=np.sort(np.concatenate([hf[:,[0,1]],hf[:,[1,2]],hf[:,[2,0]]]),1); u2,c2_=np.unique(e2,axis=0,return_counts=True); b2=np.unique(u2[c2_==1]); b2=b2[(HS["mask"][ids][b2]<.4)&(hv[b2,2]<zc+.030)&(hv[b2,1]>dst[3,1]+.010)&(r_[b2]<.085)]; d2=cKDTree(hv[b2]).query(hv)[0]; fade=np.where((HS["mask"][ids]<.4)&(hv[:,2]<zc+.05),np.minimum(fade,np.clip((d2-.0006)/.0075,0,1)),fade); print("jaw border",len(b2))
htint=np.where(~hm_&(HS["mask"][ids]<.12)&skin[ids]&(r_<.060)&(hv[:,1]<P["neck"][1]+.030),S0(np.clip((zc+.052-hv[:,2])/.040,0,1)),0)*np.clip((hv[:,1]-dst[3,1]-.004)/.02,0,1); tone_n=.35*med+.65*tone_
np.savez("out/neck.npz",v=nv,f=np.array(nf_),c=nc_.reshape(-1,3),h=nh_.ravel(),a=na_.ravel())
# ---- weights
S=lambda x: np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); N_=["pelvis","torso","head","arm_l","fore_l","hand_l","arm_r","fore_r","hand_r","leg_l","shin_l","foot_l","leg_r","shin_r","foot_r"]; w=np.zeros((len(bv),len(N_))); I=N_.index
def along(p,a,b): d=b-a; L_=np.linalg.norm(d); d=d/L_; s_=(p-a)@d; return s_,np.linalg.norm(p-a-s_[:,None]*d,axis=1),L_
armt=np.zeros(len(bv))
for s_,sg in(("l",1),("r",-1)):
    sh,el,wr=P["sh_"+s_],P["el_"+s_],P["wr_"+s_]; su,ru,Lu=along(bv,sh,el); sf,rf,Lf=along(bv,el,wr); outer=sg*(bv[:,0]-P["pelvis"][0]); side=S((su+.012)/.045)*S((.075-np.minimum(ru,np.where(sf>0,rf,9)))/.02)*(bv[:,2]>P["pelvis"][2]-.10)
    body_edge=.052+.012*S((bv[:,2]-(sh[2]-.05))/.05)+.035*S((.10-bv[:,2])/.08); side*=S((outer-body_edge)/.018+.35*(su>.05)); fo=S((sf+.016)/.032); ha=S((sf-Lf+.006)/.014); w[:,I("arm_"+s_)]=side*(1-fo); w[:,I("fore_"+s_)]=side*fo*(1-ha); w[:,I("hand_"+s_)]=side*fo*ha; armt+=side
rest=1-np.clip(armt,0,1); up=S((bv[:,2]-(P["pelvis"][2]+.005))/.075); w[:,I("torso")]=rest*up; low=rest*(1-up)
hz=P["hip_l"][2]; dl={}
for s_ in "lr":
    st,rt,Lt=along(bv,P["hip_"+s_],P["kn_"+s_]); ss,rs,Ls=along(bv,P["kn_"+s_],P["an_"+s_]); dl[s_]=np.where(bv[:,2]>P["kn_"+s_][2],rt,rs)
near=np.minimum(dl["l"],dl["r"]); boot=.04; white=(bl>.42)&(bs<.17)&((bc[:,0]<bc[:,2]+.035)|(bv[:,2]>P['kn_l'][2]))
wf_=white[bf].all(1); _,wl_=connected_components(coo_matrix((np.ones(3*wf_.sum()),(bf[wf_][:,[0,1,2]].ravel(),bf[wf_][:,[1,2,0]].ravel())),shape=(len(bv),)*2),directed=False); wc_=np.bincount(wl_); big=wc_[wl_]>1200; print('white pieces',np.sort(wc_)[::-1][:8]); white&=big|(bv[:,2]>hz)
import json,os; WHO=json.load(open('person.json')) if os.path.exists('person.json') else {}; CLOSED=WHO.get('skirt')=='closed'
if CLOSED:          # a robe that is closed all round: known by its form, whatever its colour
    from ras import raster as ra7; vis7=np.zeros(len(bv),bool); lowf=np.flatnonzero(bv[bf][:,:,2].min(1)<hz+.08)
    for deg in range(0,360,20): c9,s9=math.cos(math.radians(deg)),math.sin(math.radians(deg)); X9=bv[:,0]*c9+bv[:,1]*s9; Y9=-bv[:,0]*s9+bv[:,1]*c9; _,F9,_=ra7(np.c_[260+X9*900,260-(bv[:,2]+.17)*900,Y9].astype(float),bf[lowf].astype(np.int64),520,520); f9=np.unique(F9[F9>=0]); vis7[bf[lowf[f9]].ravel()]=True
    lev=np.arange(P['an_l'][2]+.022,hz-.05,.006); wide7=np.array([np.percentile(near[(np.abs(bv[:,2]-z)<.004)&(armt<.2)&vis7],88) if ((np.abs(bv[:,2]-z)<.004)&(armt<.2)&vis7).sum()>40 else 0 for z in lev]); boot=np.median(wide7[:10]); up7=np.flatnonzero(wide7>max(boot*1.45,.052)); HEM=float(lev[up7[0]]) if len(up7) else P['kn_l'][2]; print('hem at',round(HEM,3),'ankle',P['an_l'][2].round(3),'knee',P['kn_l'][2].round(3),'boot',boot.round(3)); LEG9=np.zeros(len(bv),bool); TOP9=HEM
    for top in np.arange(hz-.04,HEM+.015,-.01):          # legs are tubes of their own as far up as the mesh keeps them apart from the robe
        k9=(bv[bf][:,:,2].max(1)<top); _,l9=connected_components(coo_matrix((np.ones(3*k9.sum()),(bf[k9][:,[0,1,2]].ravel(),bf[k9][:,[1,2,0]].ravel())),shape=(len(bv),)*2),directed=False); feet=np.unique(l9[(bv[:,2]<P['an_l'][2]-.01)]); q9=np.isin(l9,feet[np.bincount(l9,minlength=l9.max()+1)[feet]>300])
        u9=q9&(bv[:,2]>P['an_l'][2]+.03)
        if u9.sum()>500 and np.percentile(near[u9],99.5)<.082: LEG9,TOP9=q9,top; break
    print('legs apart from the robe up to',round(float(TOP9),3),LEG9.sum())
    white=(~LEG9)&vis7&(bv[:,2]<hz+.02)&(bv[:,2]>HEM-.035)&(armt<.35)&((bv[:,2]>HEM+.010)|(near>boot*1.25))
kz=P["kn_l"][2]; rw=np.hypot(bv[:,0]-P["pelvis"][0],bv[:,1]-P["pelvis"][1]); aw=np.round((np.arctan2(bv[:,0]-P["pelvis"][0],-(bv[:,1]-P["pelvis"][1]))/(2*np.pi)+.5)*60).astype(int)%60; kw=np.clip(np.round((bv[:,2]+.5)*110).astype(int),0,109); fw=np.full((60,110),-1.); wa=white&(armt<.2)&(np.abs(bv[:,0]-P['pelvis'][0])<.125); np.maximum.at(fw,(aw[wa],kw[wa]),rw[wa]); lining=(fw[aw,kw]>0)&(rw>fw[aw,kw]-.012)      # the inner side of the white skirt goes with it
LOWC=(HEM-.036) if CLOSED else P["an_l"][2]+.075
cloth=(bv[:,2]<hz+.055)&(bv[:,2]>LOWC)&((bv[:,2]>kz+.10)|(near>(boot*1.22 if CLOSED else np.where(bv[:,2]<kz-.02,.080,.036)))|white|lining); q=cloth.astype(float)
for _ in range(10): q=W2@q
arm_=np.clip(armt*3,0,1); arm_[(np.abs(bv[:,0]-P['pelvis'][0])>.125)&(bv[:,2]>-.13)]=1; cloth=np.maximum(q,lining*1.)*(1-arm_); tealt=(not CLOSED)&(bs>.13)&(bc[:,2]>bc[:,0]+.055)&(bv[:,2]<hz-.004); dw=cKDTree(bv[white&(armt<.2)&(bv[:,2]<hz)]).query(bv)[0]; dl_=cKDTree(bv[lining&~tealt&(bv[:,2]<hz)]).query(bv)[0]; from scipy.ndimage import maximum_filter as mxf; fw2=mxf(fw,(3,7),mode=('wrap','nearest')); edge_=((fw2[aw,kw]>0)&(rw>fw2[aw,kw]-.018)&(dw<np.where(bv[:,2]>kz+.05,.0095,.026)))|((bv[:,1]>P['pelvis'][1]+.032)&(dw<.032)); trous=(tealt&(dw>.0065)&(near<.085)&~edge_).astype(float)
for _ in range(3): trous=W2@trous
trous=np.clip((trous-.3)/.4,0,1); cloth=cloth*(1-trous); print('trousers',(trous>.5).sum()); cuffs=(~white)&(bv[:,2]<kz+.02)&(near<(boot*1.22 if CLOSED else .078))&(dw>.0050)&~edge_; cu=cuffs.astype(float)
for _ in range(3): cu=W2@cu
cloth=cloth*(1-np.clip((cu-.25)/.35,0,1)); trous=np.maximum(trous,np.clip((cu-.25)/.35,0,1)); low_ok=np.clip((bv[:,2]-(LOWC-.013))/(.004 if CLOSED else .022),0,1); cloth=cloth*low_ok*low_ok*(3-2*low_ok); outer_=(white&(bv[:,2]<hz+.02)).astype(float)
cloth=np.where(bv[:,2]<kz+.03,np.where(cloth>.5,1.,0.),cloth)
if CLOSED: cloth=np.where(LEG9,0.,np.where((bv[:,2]<TOP9)&(bv[:,2]>HEM-.06)&(armt<.2),1.,cloth))
for _ in range(8): outer_=W2@outer_
left=S((bv[:,0]-P["pelvis"][0])/.030*.5+.5); lt=np.where(dl["l"]<dl["r"],1.,0.); q=lt
for _ in range(3): q=W2@q
own=cloth*left+(1-cloth)*q; zz=(hz-bv[:,2])
for s_,o in(("l",own),("r",1-own)):
    kn=S((P["kn_"+s_][2]-bv[:,2]+.022)/.044); an=S((P["an_"+s_][2]-bv[:,2]+.016)/.032); go=S((zz+.02)/.07); share=go*((1-cloth)+cloth*.74*S(zz/.18)); knc=kn*(1-cloth*.55); w[:,I("leg_"+s_)]=low*o*share*(1-knc); w[:,I("shin_"+s_)]=low*o*share*knc*(1-an*(1-cloth)); w[:,I("foot_"+s_)]=low*o*share*knc*an*(1-cloth)
w[:,0]=np.clip(1-w.sum(1),0,1)
for _ in range(8): w=.4*w+.6*(W2@w)
w/=w.sum(1,keepdims=True)
# only what nobody ever sees under the skirt is taken away: looked at from all round, a hand's breadth is kept beside what shows
from ras import raster as ra9; seen=np.zeros(len(bv),bool)
for deg in range(0,360,15):
    for tilt in(-.18,.12):
        c9,s9=math.cos(math.radians(deg)),math.sin(math.radians(deg)); X9=bv[:,0]*c9+bv[:,1]*s9; Y9=-bv[:,0]*s9+bv[:,1]*c9; q9=np.c_[260+X9*900,260-(bv[:,2]+.17+Y9*tilt)*900,Y9]; low9=(bv[bf][:,:,2].min(1)<hz+.05); I9=np.flatnonzero(low9); D9,F9,_=ra9(q9.astype(float),bf[I9].astype(np.int64),520,520); f9=np.unique(F9[F9>=0]); seen[bf[I9[f9]].ravel()]=True
hid=(~seen)&(bv[:,2]>kz-.09)&(bv[:,2]<hz+.02)&~white&~lining&(armt<.2); far9=cKDTree(bv[seen&(bv[:,2]<hz+.05)]).query(bv[hid])[0]; h9_=np.zeros(len(bv),bool); h9_[np.flatnonzero(hid)[far9>.016]]=True; hid=h9_; print("never seen",hid.sum())
wid=trous*S((hz-.02-bv[:,2])/.06)*S((bv[:,2]-P["an_l"][2]-.075)/.03)*(.10+.12*np.exp(-((bv[:,2]-(kz+.035))/.055)**2))
for _ in range(4): wid=W2@wid
bv1=bv.copy()
for s_,o in(("l",lt),("r",1-lt)):
    for p0,p1 in((P["hip_"+s_],P["kn_"+s_]),(P["kn_"+s_],P["an_"+s_])): st,_,L_=along(bv1,p0,p1); inn=(st>=0)&(st<L_)&(o>.5); ax3=p0+np.clip(st,0,L_)[:,None]*(p1-p0)/L_; bv=np.where(inn[:,None],bv1+(bv1-ax3)*wid[:,None]*np.array([1,.25,1]),bv)
# trousers that the white skirt covers are drawn in; where they show in the slit they keep their breadth
from scipy.ndimage import minimum_filter as mnf; cov=mnf((fw>0).astype(float),(5,1),mode=("wrap","nearest")); cvd=cov[aw,kw]*np.clip(trous,0,1)*S((hz+.07-bv[:,2])/.05)*S((bv[:,2]-(kz-.085))/.03)
for _ in range(14): cvd=.3*cvd+.7*(W2@cvd)
bv1=bv.copy()
for s_,o in(("l",lt),("r",1-lt)):
    for p0,p1 in((P["hip_"+s_],P["kn_"+s_]),(P["kn_"+s_],P["an_"+s_])): st,_,L_=along(bv1,p0,p1); inn=(st>=0)&(st<L_)&(o>.5); ax3=p0+np.clip(st,0,L_)[:,None]*(p1-p0)/L_; bv=np.where(inn[:,None],bv1-(bv1-ax3)*((.30+.24*S((bv1[:,2]-(kz+.10))/.05))*cvd)[:,None],bv)
print("covered trousers",(cvd>.5).sum()); hid|=(~seen)&(cvd>.75)&(bv[:,2]>kz+.10)&~white&~lining&(armt<.2)
if CLOSED:
    v7=vis7.astype(float)
    for _ in range(3): v7=np.maximum(v7,.0+W2@v7)
    hid|=(v7<.12)&(armt<.2)&(bv[:,2]<hz+.02)&((bv[:,2]>HEM+.05)); hid&=~LEG9|(bv[:,2]>HEM+.05)
    print('closed robe: inner layers',hid.sum())
drop=hid[bf].all(1); br9=(np.ptp(cloth[bf],axis=1)>.45)&(not CLOSED)&(bv[bf][:,:,2].max(1)<kz+.03); print("faces between trousers and skirt",br9.sum()); drop|=br9; print("hidden faces",drop.sum()); bf=bf[~drop]; buv=buv[~drop]
cuff_=(not CLOSED)*((bc[:,0]>bc[:,2]+.02)&(bv[:,2]>P['an_l'][2]+.085)&(bv[:,2]<kz)&~white).astype(float)*(np.abs(bv[:,0]-P['pelvis'][0])<.09)
for _ in range(6): cuff_=np.maximum(cuff_*.98,W2@cuff_)
cuff_=np.clip(cuff_*2,0,1)*(1-white*1.); print('cuff',(cuff_>.5).sum())
# ---- pictures laid over front and back
def al(p,side=1): k_=DIST/(DIST+p[:,1]*side); return np.stack([.5+side*p[:,0]*k_,.5+p[:,2]*k_],1)
N3=np.zeros_like(bv); cr=np.cross(bv[bf[:,1]]-bv[bf[:,0]],bv[bf[:,2]]-bv[bf[:,0]]); [np.add.at(N3,bf[:,k_],cr) for k_ in range(3)]; N3/=np.linalg.norm(N3,axis=1,keepdims=True)+1e-12; vis={}
for nm,side,dep in(("front",1,front),("back",-1,back)):
    e=np.array([0,-DIST*side,0])-bv; e/=np.linalg.norm(e,axis=1,keepdims=True); fr=(N3*e).sum(1); x=np.clip((fr-.3)/.35,0,1); q=al(bv,side)
    if side==1: dd=dep
    else:          # seen from behind once her own long hair is gone
        from ras import raster as ra_; R3=1024; d3,i3,_=ra_(np.c_[q[:,0]*R3,(1-q[:,1])*R3,-bv[:,1]].astype(float),bf.astype(np.int64),R3,R3); d3=np.where(i3>=0,d3,np.nan); dd=np.kron(d3,np.ones((R//R3,R//R3)))
    see=np.nan_to_num(dd,nan=9)[np.clip(((1-q[:,1])*R).astype(int),0,R-1),np.clip((q[:,0]*R).astype(int),0,R-1)]; x=x*x*(3-2*x)*((bv[:,1]*side-see)<.012)
    for _ in range(5): x=W2@x
    vis[nm]=x
fz2=lambda a_: a_.astype(np.float32)
np.savez("out/hero.npz",names=np.array(N_),joints=np.array([P[k_] for k_ in P]),jnames=np.array(list(P)),bv=fz2(bv),bf=bf.astype(np.int32),buv=fz2(buv),bw=fz2(w),bfront=fz2(vis["front"]),bback=fz2(vis["back"]),duvf=fz2(al(bv)),duvb=fz2(al(bv,-1)),cloth=fz2(cloth),trous=fz2(trous),outer=fz2(outer_),cuff=fz2(cuff_),edges=np.unique(np.sort(np.concatenate([bf[:,[0,1]],bf[:,[1,2]],bf[:,[2,0]]]),1),axis=0).astype(np.int32),hv=fz2(hv),hf=hf.astype(np.int32),huv=fz2(huv),hsrc=ids.astype(np.int32),hfade=fz2(fade),s=s,T=T,htint=fz2(htint),tone=tone_n,nv=fz2(nv),nf=np.array(nf_,np.int32),nc=fz2(nc_.reshape(-1,3)),nh=fz2(nh_.ravel()),na=fz2(na_.ravel()))
# the head part in the form talk.py knows
A2={k_:A[k_] for k_ in A}; A2.update(v=A["v"][ids],f=hf.astype(np.int32),uv=A["uv"].reshape(-1,3,2)[fk][kk].reshape(-1,3,2),w=A["w"][ids],head=A["head"][ids],duv=A["duv"][ids],throat=fz2(fade)); ok_=nw[A["bi"]]>=0; A2["bi"]=nw[A["bi"]][ok_].astype(np.int32); A2["be"]=A["be"][:,ok_]; np.savez("out/asset_hero.npz",**A2)
bnd=HS["bind"]; miss=nw[bnd]<0; kt=cKDTree(v[ids]); P9=to(HS['p'].astype(float)); sk9=np.concatenate([hv[np.unique(hf)][HS['mask'][ids][np.unique(hf)]<.05],nv]); d9=cKDTree(sk9).query(P9.reshape(-1,3),workers=-1)[0].reshape(P9.shape[:2]); lone_=(P9[...,2].mean(1)<zc+.055)&(P9[...,1].mean(1)<.02)&((d9<.0022).mean(1)>.45); print('lone hairs',lone_.sum()); good=(miss.mean(1)<.5)&~lone_; bnd=bnd[good]; miss=miss[good]; nb_=nw[bnd]; nb_[miss]=kt.query(v[bnd[miss]])[1]; np.savez("out/strands_hero.npz",p=HS["p"][good],bind=nb_.astype(np.int32),tint=HS["tint"][:len(HS["p"])][good] if len(HS["tint"])>=len(HS["p"]) else HS["stray"][good],stray=HS["stray"][good],mask=HS["mask"][ids]); print("strands kept",good.sum())
# picture of the weights
col=np.random.default_rng(1).uniform(.2,1,(len(N_),3)); im=np.full((1000,1000,3),60,np.uint8)
from ras import raster
for ox,ax,sg in((250,0,1),(750,1,1)):
    pp=np.c_[ox+(bv[:,ax]-(P["pelvis"][ax]))*1000,500-bv[:,2]*1000,bv[:,1] if ax==0 else -bv[:,0]]; d_,i_,b_=raster(pp.astype(float),bf.astype(np.int64),1000,1000); h_=i_>=0; cc=(w@col); im[h_]=((cc[bf[i_[h_]]]*b_[h_][...,None]).sum(1)*255).astype(np.uint8)
Image.fromarray(im).save("weights.jpg",quality=92)
