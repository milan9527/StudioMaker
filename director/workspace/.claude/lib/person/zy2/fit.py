"""fit.py NAME [look] : the clean head laid on the form rebuilt from the portrait (glb/NAME.glb) -> d/NAME_fit.npz  (v mm, everything of the head; scan in the same frame)"""
import sys,numpy as np,trimesh,time; sys.path[:0]=["/home/ec2-user/lab","."]; from ras import raster; from PIL import Image; from lm import detect; from scipy.spatial import cKDTree; from scipy.sparse import coo_matrix,diags; from scipy.sparse.linalg import splu; import scipy.ndimage as nd
t0=time.time(); S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); N_=sys.argv[1]; b=np.load("d/base.npz"); n0,E,I,q,tr,lt,lb=[b[k] for k in("n","E","I","q","tr","lt","lb")]; nn=len(n0); skin=np.unique(tr)
m=trimesh.load(f"glb/{N_}.glb",process=False,force="mesh"); v=np.asarray(m.vertices,float); v=np.stack([-v[:,0],v[:,2],v[:,1]],1); f=np.asarray(m.faces); uv=np.asarray(m.visual.uv,float); T=np.asarray(m.visual.material.baseColorTexture.convert("RGB")); N=np.asarray(m.vertex_normals); N=np.stack([-N[:,0],N[:,2],N[:,1]],1); print("scan",v.shape,f.shape,v.min(0).round(2),v.max(0).round(2))
H=1600; k=H/1.04; P=np.c_[v[:,0]*k+H/2,H/2-v[:,2]*k,v[:,1]]; D,J,B=raster(P,f.astype(np.int64),H,H); hit=J>=0; w=(uv[f[J[hit]]]*B[hit][...,None]).sum(1); im=np.zeros((H,H,3),np.uint8)+70; im[hit]=T[np.clip(((1-w[:,1])*len(T)).astype(int),0,len(T)-1),np.clip((w[:,0]*T.shape[1]).astype(int),0,T.shape[1]-1)]
L=detect(Image.fromarray(im)); c=L[:,:2].mean(0); h=np.ptp(L[:,1])*.85; L2=detect(Image.fromarray(im).transform((1024,1024),Image.EXTENT,[c[0]-h,c[1]-h,c[0]+h,c[1]+h],Image.BICUBIC)); L=np.c_[L2[:,0]/1024*2*h+c[0]-h,L2[:,1]/1024*2*h+c[1]-h]; Dn=np.where(hit,D,np.nan); dz=np.array([np.nanmedian(Dn[max(int(y)-2,0):int(y)+3,max(int(x)-2,0):int(x)+3]) for x,y in L]); Lm=np.c_[(L[:,0]-H/2)/k,dz,(H/2-L[:,1])/k]; np.save(f"d/{N_}_front.npy",im[::2,::2])
# 1. scale, turn, place and the 60 forms of the head, from landmarks
con=np.array([10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109]); eyep=np.r_[468:478]; good=np.isfinite(Lm).all(1); good[con]=0; good[eyep]=0; A0=(n0[tr[lt]]*lb[...,None]).sum(1); IA=(I[:,tr[lt]]*lb[None,...,None]).sum(2)
def umey(A,B,w):
    w=w/w.sum(); ma,mb=(A*w[:,None]).sum(0),(B*w[:,None]).sum(0); C=((B-mb)*w[:,None]).T@(A-ma); U,s,Vt=np.linalg.svd(C); d=np.sign(np.linalg.det(U@Vt)); D_=np.diag([1,1,d]); R=U@D_@Vt; return (s*np.diag(D_)).sum()/((A-ma)**2*w[:,None]).sum(),R,(ma,mb)
g=good; c_=np.zeros(len(I)); sc=np.abs(I).max((1,2)); eye=[np.array(x) for x in((33,133),(362,263))]
for it in range(12):
    X=A0+np.tensordot(c_,IA,1); s,R,(ma,mb)=umey(Lm[g],X[g],np.ones(g.sum())); Y=(Lm-ma)@R.T*s+mb; es=np.linalg.norm(Y[eye[0]].mean(0)-Y[eye[1]].mean(0))*1.; Y=(Y-mb)*(63.5/es)+mb; G=IA[:,g].reshape(len(I),-1); c_=np.linalg.solve(G@G.T+np.eye(len(I))*260.,G@(Y[g]-A0[g]).ravel()); c_=np.clip(c_,-2.2,2.2)
s*=63.5/es; off=np.linalg.norm(Y-A0-np.tensordot(c_,IA,1),axis=1); print("landmarks off mm",np.median(off[g]).round(2),off[g].max().round(1),"scale",s.round(1),"forms",c_.round(1)[:10]); sv=(v-ma)@R.T*s+mb; sn=N@R.T; V=n0+np.tensordot(c_,I,1)
# 2. nearest surface, stiff to soft; lids, lips, nostrils follow landmarks
ed=np.concatenate([tr[:,[0,1]],tr[:,[1,2]],tr[:,[2,0]]]); ed=np.unique(np.sort(ed,1),axis=0); inn=np.ones(nn,bool); inn[skin]=0; seen=np.load('d/seen.npy'); lin=(seen<14)&~inn; 
from scipy.sparse.csgraph import connected_components as CC
def whole(lin):
    e_=ed[~lin[ed].any(1)]; n_,l_=CC(coo_matrix((np.ones(len(e_)),(e_[:,0],e_[:,1])),(nn,nn)),directed=False); big=np.bincount(l_[~lin&~inn]).argmax(); return lin|((l_!=big)&~inn)
l9=lin.copy(); lin=whole(lin); print("loose parts to the lining",lin.sum()-l9.sum())
# thin tongues of surface into the bag go too
for _ in range(3):
    W_=coo_matrix((np.ones(len(ed)*2),(np.r_[ed[:,0],ed[:,1]],np.r_[ed[:,1],ed[:,0]])),(nn,nn)).tocsr(); sh=(W_@(lin*1.))/np.maximum(np.asarray(W_.sum(1)).ravel(),1); lin=whole((lin|(sh>.55))&~((sh<.3)&lin)&~inn)
ed=ed[~lin[ed].any(1)]; W=coo_matrix((np.ones(len(ed)*2),(np.r_[ed[:,0],ed[:,1]],np.r_[ed[:,1],ed[:,0]])),(nn,nn)).tocsr(); dg=np.asarray(W.sum(1)).ravel(); inn=np.ones(nn,bool); inn[skin]=0; seen=np.load('d/seen.npy'); lin=(seen<14)&~inn; le=ed[lin[ed].any(1)]; mk=lambda e_,w_:(lambda W_:diags(np.asarray(W_.sum(1)).ravel())-W_)(coo_matrix((np.full(len(e_)*2,w_),(np.r_[e_[:,0],e_[:,1]],np.r_[e_[:,1],e_[:,0]])),(nn,nn)).tocsr()); GL=mk(ed,.04); e9=np.concatenate([tr[:,[0,1]],tr[:,[1,2]],tr[:,[2,0]]]); e9=np.unique(np.sort(e9,1),axis=0); G9=mk(e9,.12)+mk(e9[lin[e9].any(1)],1.5); EX=inn*1.;  LP=(diags(1/np.maximum(dg,1))@W-diags((dg>0)*1.)).tocsr(); BL=LP.T@LP
def vn(P): e=np.cross(P[tr[:,1]]-P[tr[:,0]],P[tr[:,2]]-P[tr[:,0]]); o=np.stack([np.bincount(tr.ravel(),np.repeat(e[:,c],3),nn) for c in range(3)],1); return o/np.maximum(np.linalg.norm(o,axis=1,keepdims=True),1e-9)
sg=np.sign(vn(V)[np.argmin(V[:,1]+1e3*(np.abs(V[:,0])>2)+1e3*inn)][1])*-1.; keep=sv[:,2]>V[skin][:,2].min()-5; kd=cKDTree(sv[keep]); sk,snk=sv[keep],sn[keep]
Lw=np.zeros(478); Lw[good]=1.; lid=np.array([33,7,163,144,145,153,154,155,133,173,157,158,159,160,161,246,263,249,390,373,374,380,381,382,362,398,384,385,386,387,388,466]); lip=np.array([78,191,80,81,82,13,312,311,310,415,308,324,318,402,317,14,87,178,88,95,61,185,40,39,37,0,267,269,270,409,291,146,91,181,84,17,314,405,321,375]); Lw[lid]=6.; Lw[lip]=4.
Lw[lin[tr[lt]].any(1)]=0; print('lip and lid marks kept',(Lw[lip]>0).sum(),len(lip),(Lw[lid]>0).sum(),len(lid)); EX=inn*1.; r_=np.repeat(np.arange(478),3); ML=coo_matrix((lb.ravel(),(r_,tr[lt].ravel())),(478,nn)).tocsr()
eyc=[Y[[33,133]].mean(0),Y[[362,263]].mean(0)]; de=np.min([np.hypot((V[:,0]-c[0])/19.,(V[:,2]-c[2])/8.) for c in eyc],0); zone=np.ones(nn); zone[inn|lin]=0; zone*=S_((de-.75)/.5); mo=Y[[13,14]].mean(0); zone*=S_((np.hypot((V[:,0]-mo[0])/28.,(V[:,2]-mo[2])/3.)-.5)/.8); top=V[skin][:,2].max(); zone*=S_((V[:,2]-(Y[152,2]-34))/14.)*1.
Vs=V.copy()
# the ears: the part that stands out from the head, box on box, then an affine fit
EAR=[]
def rim(P,sd,zc):          # points of the shell that stands out at the side
    a=P[:,0]*sd; w=(np.abs(P[:,2]-zc)<45)&(a>40); fr=w&(P[:,1]>-45)&(P[:,1]<-22)&(np.abs(P[:,2]-zc)<20); base_=np.percentile(a[fr],90); k=w&(a>base_+9)&(P[:,1]>-25)&(P[:,1]<60); return k,base_
zc=Y[1,2]+18
for sd in(1,-1):
    k1,b1=rim(sv,sd,zc); k0,b0=rim(np.where((inn|lin)[:,None],0,V),sd,V[1].mean()*0+zc); A_,B_=sv[k1],V[k0]; lo1,hi1=np.percentile(A_,1,0),np.percentile(A_,99,0); lo0,hi0=B_.min(0),B_.max(0); print("ear",sd,"scan box",lo1.round(),hi1.round(),"head side",b1.round(1),"| ours",lo0.round(),hi0.round(),b0.round(1))
    a=V[:,0]*sd; c0=(lo0+hi0)/2; c1=(lo1+hi1)/2; ks_=(hi1-lo1)/(hi0-lo0); ks_[0]=1.; c1[0]=(hi1[0] if sd>0 else lo1[0])-((hi0[0] if sd>0 else lo0[0])-c0[0])
    e=np.flatnonzero(~inn&~lin&(a>b0+1.5)&(np.abs(V[:,2]-c0[2])<(hi0-lo0)[2]*.62)&(V[:,1]>lo0[1]-12)&(V[:,1]<hi0[1]+3)); X=(V[e]-c0)*ks_+c1; X0=X.copy(); near=(sv[:,0]*sd>50)&(np.abs(sv[:,2]-c1[2])<50); svr,snr=sv[near],sn[near]; ks=cKDTree(svr)
    for it in range(30):
        V2=V.copy(); V2[e]=X; Nv=vn(V2)[e]*sg; d,i=ks.query(X,k=6); ok=(np.einsum("nij,nj->ni",snr[i],Nv)>.5); w=ok/(1+(d/2.5)**2); sw=w.sum(1); tg=(svr[i]*w[...,None]).sum(1)/np.maximum(sw,1e-6)[:,None]; r=sw>.2; B1=np.c_[X0-c1,np.ones(len(e))]; W1=(sw*r)[:,None]; reg=np.diag([260.]*3+[0.])*20; A1=np.linalg.solve((B1*W1).T@B1+reg,(B1*W1).T@tg+reg@np.r_[np.eye(3),c1[None]]); X=B1@A1
    print("   points",len(e),"off mm",np.minimum(d[:,0],8).mean().round(2),"scale",ks_.round(2),np.diag(A1[:3]).round(2)); EAR.append((e,X))
sf=skin[~lin[skin]]; li_=np.flatnonzero(lin); eb=np.concatenate([tr[:,[0,1]],tr[:,[1,2]],tr[:,[2,0]]]); eb=np.unique(np.sort(eb,1),axis=0); eb=eb[lin[eb].any(1)]; WL=coo_matrix((np.ones(len(eb)*2),(np.r_[eb[:,0],eb[:,1]],np.r_[eb[:,1],eb[:,0]])),(nn,nn)).tocsr(); dl_=np.maximum(np.asarray(WL.sum(1)).ravel(),1)[:,None]
kf=cKDTree(Vs[sf]); d_,i_=kf.query(Vs[li_],k=60); w_=np.exp(-2*(d_/(d_[:,:1]+4.))**2); w_/=w_.sum(1,keepdims=True)
def follow(mv):
    mv=mv.copy(); mv[li_]=(mv[sf][i_]*w_[...,None]).sum(1)
    for _ in range(6): mv[li_]=(WL@mv/dl_)[li_]
    return mv
we=np.zeros(nn); te=V.copy()
for e,X in EAR: we[e]=1; te[e]=X
for it,(lam,mx) in enumerate(((300.,30.),(120.,25.),(50.,20.),(20.,14.),(8.,10.),(3.,7.),(1.,5.),(.35,4.),(.15,3.))):
    Nv=vn(V)*sg; d,i=kd.query(V[skin],k=5); wi=1/(d+.2)**2; ok=(np.einsum("nij,nj->ni",snk[i],Nv[skin])>.6)&(d<mx); wi=wi*ok; sw=wi.sum(1); dl=np.zeros((nn,3)); dl[skin]=np.where(sw[:,None]>0,(sk[i]*wi[...,None]).sum(1)/np.maximum(sw,1e-9)[:,None]-V[skin],0); wt=np.zeros(nn); wt[skin]=(sw>0)*zone[skin]; dl=Nv*np.einsum("ij,ij->i",dl,Nv)[:,None]*.9+dl*.1
    ew=we*max(0.,(1. if it<4 else .25 if it<6 else 0.)); wt=wt*(1-np.minimum(ew,1)); wl=diags(Lw*(3. if it<5 else 1.5)); rl=Y-ML@V; rl[~np.isfinite(rl)]=0; A=(BL*lam*20.+GL*lam+G9+diags(EX)+diags(wt+1e-5+inn*1.)+ML.T@wl@ML+diags(ew*4)).tocsc(); lu=splu(A); mv=np.stack([lu.solve(ew*4*(te-V)[:,c]+wt*dl[:,c]+ML.T@(wl@rl[:,c])) for c in range(3)],1); V=V+mv; o9=wt>.5
    print("fit",it,"left mm",np.median(np.linalg.norm(dl,axis=1)[o9]).round(3),"p95",np.percentile(np.linalg.norm(dl,axis=1)[o9],95).round(2),"landmarks",np.median(np.linalg.norm(rl,axis=1)[g]).round(2),"held",o9.sum())
# walls inside the nose stay inside the wings
eL=e9[lin[e9].all(1)]; _,cl=CC(coo_matrix((np.ones(len(eL)),(eL[:,0],eL[:,1])),(nn,nn)),directed=False); cm=np.bincount(cl[li_[(np.abs(n0[li_][:,0])<20)&(np.abs(n0[li_][:,2]-n0[tr[lt[13]]].mean(0)[2])<15)&(n0[li_][:,1]<-60)]]).argmax(); ismo=cl[li_]==cm; print('mouth lining',ismo.sum())
nb=li_[(~ismo)&(np.abs(V[li_][:,0])<27)&(V[li_][:,2]>Y[2,2]-9)&(V[li_][:,2]<Y[1,2]+42)&(V[li_][:,1]<Y[1,1]+60)]; rimv=np.unique(e9[lin[e9].sum(1)==1]); rimv=rimv[~lin[rimv]]; kr=cKDTree(V[rimv]); on=sf[(np.abs(V[sf][:,0])<36)&(V[sf][:,2]>Y[2,2]-14)&(V[sf][:,2]<Y[1,2]+50)&(V[sf][:,1]<Y[1,1]+70)]; kq=cKDTree(V[on]); print("walls of the nose",len(nb))
for it in range(40):
    Nv=vn(V)*sg; d,i=kq.query(V[nb],k=6); dep=np.einsum("nij,nij->ni",V[on][i]-V[nb][:,None],Nv[on][i]).min(1); rd,_=kr.query(V[nb]); need=np.clip(rd*.55,0,1.9); ps=np.clip(need-dep,0,.8); n_=Nv[on][i].mean(1); n_/=np.linalg.norm(n_,axis=1,keepdims=True)+1e-9; V[nb]-=n_*ps[:,None]
    m2=(WL@V/dl_); k9=nb[(dl_[nb,0]>2)&(rd>.8)]; V[k9]=V[k9]*.75+m2[k9]*.25
print("still out",(dep<need*.4).sum())
mb_=li_[ismo]; on=sf[(np.abs(V[sf][:,0])<65)&(np.abs(V[sf][:,2]-mo[2])<60)&(V[sf][:,1]<30)]; kq=cKDTree(V[on])
wc=(np.abs(Y[61,0]-mo[0])+np.abs(Y[291,0]-mo[0]))/2; fo=sf[(np.abs(V[sf][:,0])<65)&(np.abs(V[sf][:,2]-mo[2])<60)&(V[sf][:,1]<-25)]; kx_=cKDTree(V[fo][:,[0,2]])
for it in range(40):
    rd,_=kr.query(V[mb_]); dx=V[mb_,0]-mo[0]; ax9=np.abs(dx); V[mb_,0]=mo[0]+np.sign(dx)*np.where(ax9>wc-1.5,wc-1.5+(ax9-wc+1.5)*.80,ax9)*1.; d,i=kx_.query(V[mb_][:,[0,2]],k=4); ys=V[fo][i][...,1].max(1); need=np.clip(rd*.8,0,3.5); dep=V[mb_,1]-ys; V[mb_,1]+=np.clip(need-dep,0,1.5)
    m2=(WL@V/dl_); k9=mb_[(dl_[mb_,0]>2)&(rd>.8)]; V[k9]=V[k9]*.7+m2[k9]*.3
print("mouth still out",(dep<need*.3).sum(),"of",len(mb_))
# the bag of the mouth stays under the skin
bag=li_[(np.abs(Vs[li_][:,0]-mo[0])<48)&(np.abs(Vs[li_][:,2]-mo[2])<48)&(Vs[li_][:,1]<20)]; lipd=cKDTree(V[sf][np.hypot((V[sf][:,0]-mo[0])/29.,(V[sf][:,2]-mo[2])/5.)<1]); out=sf[(V[sf][:,1]<25)&(np.abs(V[sf][:,2]-mo[2])<60)]; ko=cKDTree(V[out])
for it in range(0):
    Nv=vn(V)*sg; d,i=ko.query(V[bag],k=8); dep=np.median(np.einsum("nij,nij->ni",V[out][i]-V[bag][:,None],Nv[out][i]),1); ld,_=lipd.query(V[bag]); need=np.clip(ld-1.5,0,4.); push=np.clip(need-dep,0,1.2); push[dep>9]=0; V[bag]-=Nv[out][i].mean(1)*push[:,None]
    if it%3==0: 
        m2=(WL@V/dl_); mk_=bag[ld>4]; V[mk_]=V[mk_]*.6+m2[mk_]*.4

dA=V-Vs; V[li_]=(Vs+follow(dA))[li_]
# a neck as slender as in the side picture; the hollow under the eyes softer
jz=np.interp(V[:,1],[Y[152,1],0.,40.],[Y[152,2],-14.,-26.]); wn=S_((jz-V[:,2]-2)/60.); ax_=np.array([0.,np.median(V[sf][np.abs(V[sf][:,2]+110)<8][:,1])]); cy_=(V[sf][np.abs(V[sf][:,2]+110)<6][:,1].min()+V[sf][np.abs(V[sf][:,2]+110)<6][:,1].max())/2; low=S_((-118-V[:,2])/45.); k_=wn*(1-low*.75); print("neck deep",np.ptp(V[sf][np.abs(V[sf][:,2]+110)<6][:,1]).round(),"axis",cy_.round(1)); V[:,1]-=(V[:,1]-cy_)*.17*k_; V[:,0]*=1-.07*k_
w8=S_((k_-.005)/.06)*S_((1.02-k_)/.35)*(~lin)*(~inn); w8[we>0]=0
for _ in range(60): m9=np.asarray(W@V)/np.maximum(dg,1)[:,None]; V=V+(m9-V)*(.5*w8)[:,None]
for c in eyc:
    w9=S_((1.5-np.hypot((V[:,0]-c[0]*.93)/19.,(V[:,2]-(c[2]-17))/9.5))/.9)*(V[:,1]<-40)*(~lin)*(~inn)
    for _ in range(70): m9=np.asarray(W@V)/np.maximum(dg,1)[:,None]; V=V+(m9-V)*(.5*w9)[:,None]
ezf=(eyc[0][2]+eyc[1][2])/2; w7=S_((np.abs(V[:,0])-44)/9.)*S_((V[:,2]-ezf+22)/12.)*S_((18-V[:,1])/14.)*(~lin)*(~inn)*(we==0); w7=np.maximum(w7,S_((V[:,2]-ezf-30)/14.)*(~lin)*(~inn)*(we==0)*.8)
for _ in range(50): 
    for l_ in(.6,-.62): m9=np.asarray(W@V)/np.maximum(dg,1)[:,None]; V=V+(m9-V)*(l_*w7)[:,None]
mir=np.arange(nn); mir[skin]=skin[cKDTree(n0[skin]).query(n0[skin]*[-1,1,1])[1]]; mk9=(~inn); V[mk9]=V[mk9]*.62+(V[mir]*[-1,1,1])[mk9]*.38
# wide skin is even: no dents of the scan; eyes, nose, mouth and ears keep their form
mz=(Y[13]+Y[14])/2; fe=np.min([np.hypot((V[:,0]-c[0])/22.,(V[:,2]-c[2]-1)/13.) for c in eyc],0); fn=np.hypot(V[:,0]/21.,(V[:,2]-Y[1,2]-2)/20.); fm=np.hypot((V[:,0]-mz[0])/25.5,(V[:,2]-mz[2])/15.); keepf=np.maximum.reduce([S_((1.35-fe)/.45),S_((1.35-fn)/.45),S_((1.35-fm)/.45)])*(V[:,1]<0); wz=(1-keepf)*(~lin)*(~inn)*(we==0)*S_((V[:,2]+135)/25.); V0_=V.copy(); wz=np.maximum(wz,(~lin)*(~inn)*(V[:,1]<-40)*np.maximum(S_((1.5-np.hypot((np.abs(V[:,0]-mz[0])-30)/9.,(V[:,2]-mz[2]-7)/8.))/.6),S_((1.5-np.hypot((np.abs(V[:,0])-17)/5.,(V[:,2]-eyc[0][2]/2-eyc[1][2]/2+10)/5.5))/.6)))
for _ in range(70):
    for l_ in(.62,-.635): m9=np.asarray(W@V)/np.maximum(dg,1)[:,None]; V=V+(m9-V)*(l_*wz)[:,None]
print("evened mm",np.percentile(np.linalg.norm(V-V0_,axis=1)[wz>.5],[50,95,100]).round(2))
# lining of the nose smooth too
ln_=nb[kr.query(V[nb])[0]>.6]
for _ in range(12): m2=(WL@V/dl_); V[ln_]=V[ln_]*.5+m2[ln_]*.5
# 3. inner parts follow the skin near them
dF=V-Vs; ii=np.flatnonzero(inn); kk=cKDTree(Vs[skin]); d,i=kk.query(Vs[ii],k=60); w=np.exp(-(d/(d[:,:1]+6.))**2*2); V[ii]=Vs[ii]+(dF[skin][i]*w[...,None]).sum(1)/w.sum(1,keepdims=True)
np.savez(f"d/{N_}_fit.npz",v=V,Y=Y,sv=sv.astype(np.float32),sn=sn.astype(np.float32),sf=f,suv=uv.astype(np.float32),R=R,lin=lin,s=s,ma=ma,mb=mb,c=c_); Image.fromarray(T).save(f"d/{N_}_tex.png"); print("seconds",round(time.time()-t0))
