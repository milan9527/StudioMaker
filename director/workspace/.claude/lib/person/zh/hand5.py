"""hand5.py : as hand4, and with the joints, sinews and veins of a real man: measured on the life cast of Lincoln's left hand (Smithsonian, ../real/disp.py) and the breadths along the fingers of a photographed hand. the man's hand: form from MHR (scans of people), colour, nails and lines from two photographs; no relief is read out of a picture -> ../zb/d/hands.npz"""
import sys,numpy as np,trimesh; sys.path[:0]=["/home/ec2-user/lab"]; from ras import raster; from PIL import Image; import scipy.ndimage as nd; from scipy.interpolate import RBFInterpolator
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); un=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12); Z=np.load("../mhr/poses.npz"); N_=[str(x) for x in Z["names"]]; I=N_.index; J=Z["jf"].astype(float); F=Z["f"]; fing=("index","middle","ring","pinky")
V0,F0=trimesh.remesh.subdivide_loop(Z["flat"].astype(float),F,iterations=3); Vr,F1=trimesh.remesh.subdivide_loop(Z["rel"].astype(float),F,iterations=3); assert (F0==F1).all(); at=lambda a:trimesh.remesh.subdivide_loop(a.astype(float),F,iterations=3)[0]; Wt=at(np.c_[Z["fing"][:,0],Z["fing"][:,1:].sum(1),Z["hand"]]); n=len(V0); print("points",n)
def nrm(V,F): e=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); return un(np.stack([np.bincount(F.ravel(),np.repeat(e[:,c],3),len(V)) for c in range(3)],1))
N0=nrm(V0,F0); N0*=np.sign((N0*(V0-V0.mean(0))).sum()); wr=J[I("l_wrist")]; dn=un(J[I("l_middle1")]-wr); ac=J[I("l_index1")]-J[I("l_pinky1")]; ac=un(ac-dn*(ac@dn)); pal=-np.cross(ac,dn); K=5000.
def walk(M,a,d,mx=900):
    t=np.arange(0,mx,.5); p=a+d*t[:,None]; x,y=np.round(p[:,0]).astype(int),np.round(p[:,1]).astype(int); ok=(x>=0)&(y>=0)&(x<M.shape[1])&(y<M.shape[0]); v=np.zeros(len(t),bool); v[ok]=M[y[ok],x[ok]]; i=np.flatnonzero(~v); return p[i[0]] if len(i) else p[-1]
def marks(M,Q,first=(.62,.72,.82,.92)):
    a,b,c=[np.array(q,float) for q in Q]; e=walk(M,c,un(c-b)); o=[]
    for p,q,ts in((a,b,first),(b,c,(0.,.14,.3,.5,.7,.86)),(c,e,(0.,.15,.3,.45,.6,.74,.86,.94))):
        u=un(q-p); m_=np.array([-u[1],u[0]])
        for t in ts: m=p+(q-p)*t; l_,r_=walk(M,m,m_,170),walk(M,m,-m_,170); o+=[l_,(l_+r_)/2,r_]
    return np.array(o+[e,a])
def skinmask(A): m=(A[...,0]>A[...,2]*.98); m=nd.binary_opening(m,iterations=2); l,_=nd.label(m); s=np.bincount(l.ravel()); s[0]=0; return nd.binary_fill_holes(l==s.argmax())
def tps(S,D): _,i=np.unique(S.round(),axis=0,return_index=True); return RBFInterpolator(S[i],D[i],kernel="thin_plate_spline",smoothing=2.)
def fit(A,Lp,side):
    """side +1: back of the hand, -1: palm; returns for every point its place in the picture"""
    X=lambda P:np.c_[-side*((P-wr)@ac)*K+800,(P-wr)@dn*K+420]; dep=(V0-wr)@pal*side; _,T,_=raster(np.c_[X(V0),dep],F0.astype(np.int64),1600,1550); Mm=nd.binary_fill_holes(T>=0); Mp=skinmask(A); S,D=[],[]; j=lambda a:X(J[I("l_"+a)][None])[0]
    for i,f in enumerate(fing): S.append(marks(Mm,[j(f"{f}{a}") for a in(1,2,3)])); D.append(marks(Mp,[Lp[5+4*i+a] for a in(0,1,2)]))
    w1,w2=j("wrist"),Lp[0]; S+= [w1[None],j("thumb2")[None],j("thumb1")[None]]; D+=[w2[None],Lp[2][None],Lp[1][None]]; k1,k2=(j("index1")+j("pinky1"))/2,(Lp[5]+Lp[17])/2
    for t in(-.35,-.15,.05,.25,.45,.65,.85):
        for s_ in(1,-1):
            if s_==-side and t>.1: continue
            a=[walk(M,p+(q-p)*t,np.array([s_*1.,0.]),700) for M,p,q in((Mm,w1,k1),(Mp,w2,k2))]; S.append(a[0][None]); D.append(a[1][None])
    P=tps(np.concatenate(S),np.concatenate(D))(X(V0))
    # the thumb has its own front: seen along the way it bends
    tip=J[I("l_thumb_null")]; b=J[I("l_thumb3")]; a=J[I("l_thumb2")]; dt=un(tip-a); pu=un(np.array([-.83,.28,.47])@np.stack([ac,pal,dn])); pu=un(pu-dt*(pu@dt)); la=np.cross(dt,pu); la*=np.sign(la@ac)*-1.          # to the outer side of the picture
    g=-side; la=la*(1 if side>0 else -1); Xt=lambda P:np.c_[(P-a)@la*K*1.+500,(P-a)@dt*K+500]; tf=(Wt[:,0]>.45)[F0].all(1); _,T,_=raster(np.c_[Xt(V0),(V0-a)@pu*side],F0[tf].astype(np.int64),1000,1100); Mt=nd.binary_fill_holes(T>=0); R=lambda q:q
    S1=marks(Mt,[Xt(a[None])[0],Xt(b[None])[0],Xt((b+(tip-b)*.62)[None])[0]],(.45,.6,.75,.9)); D1=marks(Mp,[Lp[10],Lp[11],Lp[12]] if side>0 else [Lp[6],Lp[7],Lp[8]],(.45,.6,.75,.9))          # the end of a finger seen squarely serves for the thumb
    # left and right of both must agree
    c1=(S1[0]-S1[2])@np.array([1,0]); ud=un(Lp[4]-Lp[2]); c2=1.; Pt=tps(S1,D1)(Xt(V0)); w=S_((Wt[:,0]-.62)/.33)[:,None]; np.savez(f"hd/dbg{side}.npz",S=np.concatenate(S),D=np.concatenate(D),S1=S1,D1=D1,Mt=Mt); return P*(1-w)+Pt*w,Mp
lin=lambda c:np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4); TG=np.array([.505,.285,.200]); TP=np.array([.560,.312,.232]); g=nd.gaussian_filter
def detail(A,M,sig):
    L=lin(A/255); m=nd.binary_erosion(M,iterations=3).astype(float); w=g(m,sig)+1e-4; lo=np.stack([g(L[...,c]*m,sig)/w for c in range(3)],-1); d=L/np.maximum(lo,.02); i=nd.distance_transform_edt(m<.5,return_distances=False,return_indices=True); return np.clip(d,.45,1.6)[tuple(i)]
smp=lambda a,P:np.stack([nd.map_coordinates(a[...,c],[P[:,1],P[:,0]],order=1,mode="nearest") for c in range(a.shape[-1])],1)
import mediapipe as mp; from mediapipe.tasks import python as MP; from mediapipe.tasks.python import vision as MV
def lms(im): D=MV.HandLandmarker.create_from_options(MV.HandLandmarkerOptions(base_options=MP.BaseOptions(model_asset_path="hd/hand_landmarker.task"),num_hands=1,min_hand_detection_confidence=.2)); r=D.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(im.astype(np.uint8)))); return np.array([[p.x*im.shape[1],p.y*im.shape[0]] for p in r.hand_landmarks[0]])
A=np.asarray(Image.open("base.png").convert("RGB"),float); LA=lms(A); Bp=np.asarray(Image.open("d/h7/p6.png").convert("RGB"),float)[:,::-1]; LB=lms(Bp); PA,MA=fit(A,LA,1); PB,MB=fit(Bp,LB,-1)
# nails of the picture: paler and less yellow than the skin round them
s_=(A[...,0]-A[...,2])/np.maximum(A[...,0],1); s_=g(s_,1.5); nail=np.zeros(A.shape[:2]); yy,xx=np.mgrid[:A.shape[0],:A.shape[1]]
for t in(4,8,12,16,20):
    c=LA[t]; u=un(LA[t]-LA[t-1]); c=c+u*6; r=np.hypot(xx-c[0],yy-c[1]); R=58. if t==4 else 46.; ring=(r<R*1.5)&MA; sk=np.percentile(s_[ring],80); lo=np.percentile(s_[ring&(r<R*.45)],40); m=(s_<(sk*.45+lo*.55))&(r<R)&nd.binary_erosion(MA,iterations=2); l,_=nd.label(nd.binary_opening(m,iterations=3)); k=l[int(c[1]),int(c[0])] or np.bincount(l[(r<R*.5)&(l>0)]).argmax(); m=nd.binary_fill_holes(l==k); m=nd.binary_closing(m,nd.generate_binary_structure(2,1),iterations=6); m=g(m.astype(float),6.)>.5; nail=np.maximum(nail,m); print("nail",t,"px",m.sum(),"skin",sk.round(2),"nail tone",lo.round(2))
nd_=g(nail,2.2); dA,dB=detail(A,MA,30.),detail(Bp,MB,26.); fa=-(N0@pal); back=S_((fa+.30)/.45)          # seen from the back of the hand
tp=un(np.array([-.83,.28,.47])@np.stack([ac,pal,dn])); th=S_((Wt[:,0]-.5)/.35); back=back*(1-th)+S_((-(N0@tp)+.25)/.45)*th
dA2=detail(A,MA,11.); mcp=S_((Wt[:,1]-.35)/.5)[:,None]; fth=-(N0@tp); mid=4*S_((Wt[:,0]-.62)/.33)*(1-S_((Wt[:,0]-.62)/.33)); near=S_((Wt[:,0]-.04)/.10)*(1-S_((Wt[:,0]-.70)/.2))          # where a picture sees the skin squarely; elsewhere plain skin
inA=smp(g(nd.binary_erosion(MA,iterations=5).astype(float),4.)[...,None],PA)[:,0]; inB=smp(g(nd.binary_erosion(MB,iterations=6).astype(float),4.)[...,None],PB)[:,0]; fcA=fa*(1-th)+fth*th; a_,b_=J[I('l_thumb2')],J[I('l_thumb3')]; hth=(V0-a_)@un(b_-a_)/np.linalg.norm(b_-a_); rT=(1-S_((Wt[:,0]-.04)/.3))+S_((Wt[:,0]-.85)/.12)*S_((hth-.42)/.3); rA=(rT*S_((inA-.6)/.35)*S_((fcA-.12)/.35))[:,None]; rB=(rT*S_((inB-.6)/.35)*S_((-fcA-.25)/.35)*(1-.8*th))[:,None]; rim=S_((((V0-wr)@ac)*1000-17)/9)*(1-S_((Wt[:,1]-.30)/.35))*(1-S_((Wt[:,0]-.85)/.12))          # the fold between thumb and forefinger: plain skin
from scipy.sparse import coo_matrix
eg=np.unique(np.sort(np.r_[F0[:,[0,1]],F0[:,[1,2]],F0[:,[2,0]]],1),axis=0); Mg=coo_matrix((np.ones(2*len(eg)),(np.r_[eg[:,0],eg[:,1]],np.r_[eg[:,1],eg[:,0]])),(n,n)).tocsr(); dgg=np.asarray(Mg.sum(1)).ravel()
def soft(a,it=14):
    for _ in range(it): a=.5*a+.5*(Mg@a)/dgg
    return a
rA=soft(rA[:,0]*(1-rim)*(.75+.25*np.maximum(mcp[:,0],th)))[:,None]; rB=soft(rB[:,0]*(1-rim))[:,None]; back=soft(back,8); cA=smp(dA,PA)*mcp+smp(dA2,PA)*(1-mcp); cA=1+(cA-1)*rA; cB=1+(smp(dB,PB)-1)*rB; col=TG*cA*back[:,None]+TP*(cB**.85)*(1-back[:,None]); nl=smp(nd_[...,None],PA)[:,0]*S_((back-.5)/.3)*S_((np.maximum(Wt[:,0],Wt[:,1])-.6)/.3)*((1-th)+th*S_((hth-.9)/.2)); hp=np.log(np.maximum(g(A.mean(2),1.2),5))-np.log(np.maximum(g(A.mean(2),6.),5)); hq=np.log(np.maximum(g(Bp.mean(2),1.5),5))-np.log(np.maximum(g(Bp.mean(2),8.),5)); hg=np.clip(smp(hp[...,None],PA)[:,0]*back*rA[:,0]*(.25+.75*mcp[:,0])+smp(hq[...,None],PB)[:,0]*(1-back)*rB[:,0],-.25,.12)*(1-nl)
col=np.clip(col,.02,.85); Image.fromarray(np.clip(np.stack([A[...,0]*(1-.5*nail),A[...,1],A[...,2]],-1),0,255).astype(np.uint8)).resize((480,660)).save("/tmp/cg/z/v2.jpg",quality=88)
# ---- what the mean of many people has lost
Q=np.load("../real/linc/disp.npz"); eg=np.unique(np.sort(np.r_[F0[:,[0,1]],F0[:,[1,2]],F0[:,[2,0]]],1),axis=0); O_=(Wt[:,2]>.05)&(Wt[:,2]*0+1>0)
JR=Z["jr"].astype(float); NR=nrm(Vr,F0); NR*=np.sign((NR*(Vr-Vr.mean(0))).sum()); KN,KV,KF=[float(x) for x in __import__("os").environ.get("KN",".62,.38,1.").split(",")]
# shares of every finger: place along it (0..3 in joints), across, over the bone
fw=Z["fing"]; fa_=np.c_[at(fw[:,:3]),at(fw[:,2:])[:,1:]]; ff=np.argmax(fa_,1); top=fa_.max(1); acr=un(JR[I("l_index1")]-JR[I("l_pinky1")]); XA=Vr.copy(); tt=np.full(n,-9.); dors=np.zeros(n); px=np.r_[0,1,1.12,1.25,1.4,1.55,1.7,1.85,2.,2.12,2.25,2.4,2.55,2.7,2.82,2.92,3.02]
# breadth of the photographed fingers as a share of that at the middle joint (prof.py: mean of back and palm), index .. little
PR=dict(index=(.99,1.,1.,1.,.965,.91,.875,.875,.895,.915,.905,.875,.83,.765,.66,.50,.2),middle=(.95,.985,1.,.99,.94,.895,.87,.87,.88,.90,.905,.89,.86,.84,.76,.55,.2),ring=(.97,1.,1.,.98,.925,.875,.855,.855,.865,.885,.89,.875,.86,.845,.775,.555,.2),pinky=(1.,.99,1.,1.,.975,.935,.90,.89,.905,.935,.92,.88,.84,.775,.66,.46,.2)); PIP=dict(index=21.,middle=21.3,ring=19.6,pinky=17.6)          # mm, joint breadths of tall Chinese men (GB 10000: forefinger 21 and 18 at P95)
for k_,f in enumerate(fing):
    j=[JR[I(f"l_{f}{a}")] for a in(1,2,3)]+[JR[I(f"l_{f}_null")]]; s_=np.flatnonzero((ff==k_+1)&(top>.35)); p=Vr[s_]; t=np.full(len(s_),-9.); best=np.full(len(s_),9.); C=np.zeros((len(s_),3)); U=np.zeros((len(s_),3))
    for b in range(3):
        d=j[b+1]-j[b]; l=np.linalg.norm(d); d=d/l; h=(p-j[b])@d/l; hc=np.clip(h,-.6 if b==0 else 0,1.25 if b==2 else 1); c=j[b]+d*(hc*l)[:,None]; e=np.linalg.norm(p-c,axis=1); k=e<best; best[k]=e[k]; t[k]=(b+hc)[k]; C[k]=c[k]; U[k]=d
    w_=un(acr-U*(U@acr)[:,None]); do=np.cross(w_,U); do*=np.sign((do*NR[s_]).sum(1)[np.argmax(do@un(NR[s_].mean(0)))]) if 0 else 1; dk=-np.cross(acr,un(j[1]-j[0])); do*=np.sign(do@dk)[:,None]; x=((p-C)*w_).sum(1); y=((p-C)*do).sum(1); ed_=np.linspace(-.5,3.1,73); bi=np.clip(np.digitize(t,ed_)-1,0,71); cw=np.array([np.percentile(x[bi==q],99)-np.percentile(x[bi==q],1) if (bi==q).sum()>40 else np.nan for q in range(72)]); mid=np.array([(np.percentile(x[bi==q],99)+np.percentile(x[bi==q],1))/2 if (bi==q).sum()>40 else 0 for q in range(72)]); xc=(ed_[1:]+ed_[:-1])/2; g_=np.isfinite(cw); cur=nd.gaussian_filter1d(np.interp(xc,xc[g_],cw[g_]),1.2)*1000; mid=nd.gaussian_filter1d(mid,1.5); want=np.interp(xc,px,PR[f])*PIP[f]; rat=np.clip(want/cur,.86,1.18); rat=np.where(xc>2.86,rat[np.searchsorted(xc,2.86)],rat); rat=nd.gaussian_filter1d(rat,1.); r_=np.interp(t,xc,rat); on=S_((t-.50)/.30)*S_((top[s_]-.5)/.4); m_=np.interp(t,xc,mid); dx=(x-m_)*(r_-1)*on*KF; sh=S_((t-.55)/.2); print(f,"now",np.interp([.8,1,1.12,1.4,1.7,2,2.15,2.4,2.7],xc,cur).round(1),"want",np.interp([.8,1,1.12,1.4,1.7,2,2.15,2.4,2.7],xc,want).round(1))
    # over the bone: the heads of the joints stand out on the back, the shaft between lies lower; below, the pads swell between the creases
    G1=lambda c,w:np.exp(-.5*((t-c)/w)**2); up=S_((y*1000-1.)/5.); dn_=S_((-y*1000-1.)/5.); cen=np.exp(-.5*(x*1000/5.2)**2); dy=up*(1.05*G1(1.03,.15)*cen+.60*G1(2.05,.13)*cen-.45*G1(1.52,.20)-.25*G1(.62,.12))+dn_*(-.45*G1(1.,.07)-.45*G1(2.0,.07)+.35*G1(1.5,.2)+.30*G1(2.55,.18))*-1.*-1.
    XA[s_]=Vr[s_]+w_*dx[:,None]+do*((up*dy-dn_*dy)*on*KF/1000)[:,None]; tt[s_]=t; dors[s_]=up*on
# the measured relief: its broad part (heads of the bones, sinews) and its fine part (veins, folds)
from scipy.sparse import coo_matrix
Mg=coo_matrix((np.ones(2*len(eg)),(np.r_[eg[:,0],eg[:,1]],np.r_[eg[:,1],eg[:,0]])),(n,n)).tocsr(); dgg=np.asarray(Mg.sum(1)).ravel()
def smo(a,it):
    for _ in range(it): a=.35*a+.65*(Mg@a)/dgg
    return a
wrr=JR[I("l_wrist")]; J0=Z["jf"].astype(float); hh=(V0-J0[I("l_wrist")])@un(J0[I("l_middle1")]-J0[I("l_wrist")])*1000; nd0=-(N0@pal); mk=Q["m"]*S_((hh-4)/22.)*(1-S_((tt-.86)/.34))*S_((np.maximum(nd0,(Wt[:,0]>.5)*1.)+.35)/.6); mk=np.minimum(mk,smo((mk>.5)*1.,40)); mk=smo(mk,60); d_=Q["d"].copy(); den=smo(Q["m"],60)+1e-3; fill=smo(d_*Q["m"],60)/den; d_=np.where(Q["m"]>.5,d_,fill); lo=smo(d_,110); hi_=smo(d_,5)-lo; lo-=np.clip(smo(smo(lo*mk,900),900)/np.maximum(smo(smo(mk,900),900),.05),-2.5,2.5)*.8; lo=2.2*np.tanh(lo/2.2); rel=(KN*lo+KV*hi_)*mk; vein=np.clip(hi_,0,1.2)*mk*(hh<72)
fold=np.zeros(n); xs=np.zeros(n); rj=np.zeros(n); rgn=np.random.default_rng(4)
for k_,f in enumerate(fing):
    s_=np.flatnonzero((ff==k_+1)&(top>.5)&(tt>.6)); j=[JR[I(f"l_{f}{a}")] for a in(1,2,3)]+[JR[I(f"l_{f}_null")]]; L_=[np.linalg.norm(j[a+1]-j[a])*1000 for a in range(3)]; b=np.clip(tt[s_],0,2.999).astype(int); mm_=np.where(b==0,(tt[s_]-1)*L_[0],np.where(b==1,(tt[s_]-1)*L_[1],L_[1]+(tt[s_]-2)*L_[2])); P0=np.array(j)[b]; d=un(np.array(j)[b+1]-P0); w_=un(acr-d*(d@acr)[:,None]); x=((XA[s_]-P0)*w_).sum(1)*1000; wob=.45*np.sin(x*.9+k_)+.3*np.sin(x*1.9+2*k_)
    for c,hw,places in((0.,7.,(-4.6,-3.1,-1.7,-.5,.8,2.2,3.7)),(L_[1],5.,(-2.4,-1.0,.5,1.9))):
        for q,m0 in enumerate(places):
            m0+=rgn.uniform(-.3,.3); cu=(m0*.5)*(1-(x/hw)**2)*-.35; y=mm_-c-m0-cu-wob*.6; fold[s_]-=np.exp(-.5*(y/.24)**2)*S_((1-np.abs(x)/(hw*rgn.uniform(.75,1.05)))/.35)*dors[s_]*rgn.uniform(.55,1.)*(1 if c==0 else .7)
        rj[s_]=np.maximum(rj[s_],np.exp(-.5*((mm_-c)/4.6)**2)*dors[s_])
# the heads of the hand bones: where the cast stands out at the knuckles
kn=np.zeros(n); 
for f in fing: kn=np.maximum(kn,np.exp(-.5*(np.linalg.norm(XA-JR[I(f"l_{f}1")],axis=1)*1000/15.5)**4)*S_((-(N0@pal)-.1)/.6)*(tt<.5))
rel=rel+fold*.26; red_=np.clip(rj*.85+kn*.75,0,1)[:,None]; vn=S_((vein-.12)/.5)[:,None]; col=col*(1+red_*np.array([.02,-.13,-.12]))*(1-vn*np.array([.17,.07,.05]))*(1+np.clip(fold,-1,0)[:,None]*np.array([.20,.32,.34])); cav=np.clip(-hi_*mk,0,1)[:,None]; col=col*(1-cav*np.array([.06,.10,.10])); O_col=np.clip(col,.02,.85)
N5=nrm(XA,F0); N5*=np.sign((N5*(XA-XA.mean(0))).sum()); Vr=XA+N5*(rel/1000)[:,None]; print("relief mm",np.percentile(rel[mk>.5],[1,10,50,90,99]).round(2)); np.savez("../real/linc/rel.npz",rel=rel,vein=vein,tt=tt,dors=dors,ff=ff,top=top,mk=mk,hh=hh)
# ---- the nails: a plate a little sunk into its fold, a thin free edge
Nr=nrm(Vr,F0); Nr*=np.sign((Nr*(Vr-Vr.mean(0))).sum()); ed=4*nl*(1-nl); X=Vr-Nr*(ed*.00028)[:,None]+Nr*(S_((nl-.6)/.4)*.00010)[:,None]
# ---- to the wrists
st=np.load("../zb/d/stand.npz"); P=st["P"]; bones=[str(b) for b in st["bones"]]; B=bones.index; jr=Z["jr"].astype(float); wr1=jr[I("l_wrist")]; el=jr[I("l_lowarm")]; f1=un(wr1-el); d1=un(jr[I("l_middle1")]-wr1); a1=jr[I("l_index1")]-jr[I("l_pinky1")]; a1=un(a1-d1*(a1@d1)); bk1=np.cross(a1,d1); bk1=un(bk1); O=dict(f=F0.astype(np.int32),col=O_col.astype(np.float32),nail=np.clip(nl,0,1).astype(np.float32),hgt=hg.astype(np.float32),back=back.astype(np.float32))
def basis(d,b): b=un(b-d*(b@d)); return np.stack([d,b,np.cross(d,b)],1)
for S,nm,sg,tw in((".L","L",1,.42),(".R","R",-1,.34)):
    w_,e_=P[B("wrist"+S)],P[B("lowerarm01"+S)]; fw=un(w_-e_); dv=un(np.array([sg*.03,-.10,-1.])*.6+fw*.4); bv=np.array([1.,-tw,0.])          # the back of the hand looks outwards and a little forward (left hand)
    if sg<0: dv=dv*[-1,1,1]
    R=basis(dv,bv)@basis(d1,bk1).T; O[nm+"_Rm"]=(np.diag([-1.,1,1])@R if sg<0 else R); O[nm+"_o"]=w_+fw*.004; Y=(X-wr1)@R.T
    if sg<0: Y=Y*[-1,1,1]
    Y=Y+w_+fw*.004; h=(Y-w_)@un(w_-e_); ax_=un(w_-e_); c_=w_+np.outer(h,ax_); sh_=1-.16*S_((-h+.004)/.03); Y=c_+(Y-c_)*sh_[:,None]; O[nm+"_v"]=Y.astype(np.float32); O[nm+"_k"]=h>-.034; print(nm,"finger tips lowest",Y[:,2].min().round(3),"x",Y[:,0].min().round(3),Y[:,0].max().round(3))
# along each nail: 0 at the fold, 1 at the free edge
nu=np.full(n,.5); 
for k_,f in enumerate(("thumb",)+fing):
    s_=np.flatnonzero((nl>.4)&(ff==k_)&(top>.5)); a_,b_=JR[I(f"l_{f}3")],JR[I(f"l_{f}_null")]
    if len(s_)<50: print("no nail",f); continue
    v_=(Vr[s_]-a_)@un(b_-a_); lo_,h2=np.percentile(v_,[1,99.5]); nu[s_]=(v_-lo_)/(h2-lo_); print("nail",f,"long mm",round((h2-lo_)*1000,1))
O["nu"]=nu.astype(np.float32); np.savez("../zb/d/hands.npz",**O)
if "dbg" in sys.argv:
    im=Image.new("RGB",(990,500)); d1=np.load("hd/dbg1.npz"); from PIL import ImageDraw
    a=Image.fromarray((d1["Mt"]*150+40).astype(np.uint8)).convert("RGB"); d=ImageDraw.Draw(a); [d.text((x-4,y-6),str(i),fill=(255,80,80)) for i,(x,y) in enumerate(d1["S1"])]; im.paste(a.crop((350,350,750,1000)).resize((300,487)),(0,0)); b=Image.fromarray(A.astype(np.uint8)); d=ImageDraw.Draw(b); [d.text((x-4,y-6),str(i),fill=(255,0,0)) for i,(x,y) in enumerate(d1["D1"])]; im.paste(b.crop((100,580,460,940)).resize((340,340)),(310,0))
    # the thumb of the hanging hand from four sides, colour and nail
    tv=(Wt[:,0]>.5); ft=F0[tv[F0].all(1)]; Nx=nrm(X,F0); Nx*=np.sign((Nx*(X-X.mean(0))).sum()); T_=jr[I("l_thumb_null")]; A_=jr[I("l_thumb2")]; u=un(T_-A_); b0=un(a1-u*(a1@u)); c0=np.cross(u,b0)
    for q,an in enumerate((0,90,180,270)):
        t=np.radians(an); vx=b0*np.cos(t)+c0*np.sin(t); vy=-b0*np.sin(t)+c0*np.cos(t); pq=np.c_[(X-A_)@vx*1500+42,(X-A_)@u*1500+20,(X-A_)@vy]; D,T,Bc=raster(pq,ft.astype(np.int64),85,130); m=T>=0; cc=np.zeros((130,85,3))+.2; v_=(col*(1-nl[:,None])+nl[:,None]*np.array([0,.8,1])); nn=(Nx[ft[T[m]]]*Bc[m][...,None]).sum(1); cc[m]=((v_[ft[T[m]]]*Bc[m][...,None]).sum(1)**.45)*(.45+.55*np.clip(-(nn@vy),0,1))[:,None]; im.paste(Image.fromarray((cc.clip(0,1)*255).astype(np.uint8)).resize((170,260)),(655+(q%2)*168,(q//2)*240))
    im.save("/tmp/cg/z/v.jpg",quality=90)
if "dbg2" in sys.argv:
    e_=np.unique(np.sort(np.r_[F0[:,[0,1]],F0[:,[1,2]]],1),axis=0); zone=(Wt.max(1)*0+Wt[:,2]>.5)&(Wt[:,1]<.5)&(Wt[:,0]<.8); q=zone[e_].all(1); e_=e_[q]
    for nm,a in dict(col=col.mean(1),hgt=hg,nail=nl,rA=rA[:,0],rB=rB[:,0],back=back,PAx=PA[:,0],PAy=PA[:,1],inA=inA).items(): d=np.abs(a[e_[:,0]]-a[e_[:,1]]); i=d.argmax(); v_=e_[i,0]; print(nm,"max step",d.max().round(3),"p99.9",np.percentile(d,99.9).round(3),"at Wt",Wt[v_].round(2),"PA",PA[v_].round(),"flat mm",((V0[v_]-wr)@np.stack([ac,pal,dn],1)*1000).round())
    l=np.linalg.norm(X[e_[:,0]]-X[e_[:,1]],axis=1); i=l.argmax(); print("longest edge mm",l.max()*1000,"median",np.median(l)*1000, Wt[e_[i,0]].round(2)); N3=nrm(Vr,F0); d=(N3[e_[:,0]]*N3[e_[:,1]]).sum(1); i=np.argsort(d)[:6]; print("sharpest bends deg",np.degrees(np.arccos(np.clip(d[i],-1,1))).round(),[((V0[e_[k,0]]-wr)@np.stack([ac,pal,dn],1)*1000).round().tolist() for k in i])
