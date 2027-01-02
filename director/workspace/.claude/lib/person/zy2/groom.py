"""groom.py HEAD HAIRSCAN OUT : hair combed up into a knot on the crown; hairline and thickness from the rebuilt head with hair -> OUT.npz (mm)"""
import sys,numpy as np,time; from scipy.spatial import cKDTree; from scipy.sparse import coo_matrix,diags; from scipy.sparse.linalg import splu,cg; import scipy.ndimage as nd
T0=time.time(); S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); Hd,Hs,out_=sys.argv[1:4]; rg=np.random.default_rng(7); z=np.load(f"d/{Hd}_dense.npz"); r=np.load(f"d/{Hs}_reg.npz"); h=np.load(f"d/{Hd}_head.npz"); ML=h["ML"]; n2=224653; say=lambda *a:print(*a,round(time.time()-T0),"s",flush=True)
q=z["q"]; XA=z["X"].astype(float); D=np.load("d/tmp2.npz"); 
# level 2 grid: every fine quad holds one old point (its first corner)
tri=D["tri"]; e=np.cross(XA[q[:,2]]-XA[q[:,0]],XA[q[:,3]]-XA[q[:,1]]); N=np.stack([np.bincount(q.ravel(),np.repeat(e[:,c],4),len(XA)) for c in range(3)],1); N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12; N*=float(z["sg"])
ez=h["ball"][:,2].mean(); reg=np.flatnonzero((XA[:,2]>ez-75)&z["out"]&((XA[:,1]>-95))&(XA[:,2]>np.where(XA[:,1]<15,ez-32,-99))); mp=np.full(len(XA),-1); mp[reg]=np.arange(len(reg)); X,N=XA[reg],N[reg]; qq=mp[q]; qq=qq[(qq>=0).all(1)]; ed=np.unique(np.sort(np.r_[qq[:,[0,1]],qq[:,[1,2]],qq[:,[2,3]],qq[:,[3,0]]],1),axis=0); W=coo_matrix((np.ones(2*len(ed)),(np.r_[ed[:,0],ed[:,1]],np.r_[ed[:,1],ed[:,0]])),(len(X),)*2).tocsr(); dg=np.maximum(np.asarray(W.sum(1)).ravel(),1)
def sm(a,k):
    for _ in range(k): a=.5*a+.5*((W@a).T/dg).T
    return a
# where hair is
lum=r["c"].astype(float)@[.3,.59,.11]/255; sv=r["v"].astype(float); kd=cKDTree(sv); d,i=kd.query(X+N*2.,k=24,workers=-1); dark=((lum[i]<.285)*np.exp(-(d/6.)**2)).sum(1)/np.exp(-(d/6.)**2).sum(1); dark=sm(dark,20); Rz=z['rest'][reg].astype(float); pin=(np.abs(Rz[:,0])>np.interp(Rz[:,2],[-14,10,20,26,32,38],[72,73.5,75.6,77.6,79.9,80.3]))&(Rz[:,2]<37.5)&(Rz[:,2]>-14)&(Rz[:,1]>-13)&(Rz[:,1]<20); pd=cKDTree(X[pin]).query(X)[0]; ear=pd<.4; nap=(X[:,1]>12)&(X[:,2]<ez-63+.0042*X[:,0]**2); dark[ear]=0; top=S_((X[:,2]-(ez+72))/15.)*S_((X[:,1]+60)/15.); dark=np.maximum(dark,top); dark=np.maximum(dark,S_((X[:,1]-60)/10.)*S_((X[:,2]-(ez-38))/10.)); mirror=cKDTree(X).query(X*[-1,1,1])[1]; dark=.5*(dark+dark[mirror]); 
ctr=(dark>.5)&(X[:,2]>ez+45)&(X[:,1]<-35)&(np.abs(X[:,0])<40); zl=np.array([X[ctr&(np.abs(X[:,0]-a)<2.)][:,2].min() for a in range(0,37,4)]); print("hairline z over x",zl.round()); zc=zl.copy(); zc[0]=max(zc[0],zc[2]-3.5); zc[1]=max(zc[1],zc[2]-2.5); tgt=np.interp(np.abs(X[:,0]),np.arange(0,37,4),zc); cutp=(np.abs(X[:,0])<12)&(X[:,1]<-50); dark[cutp]=np.minimum(dark[cutp],S_((X[cutp,2]-tgt[cutp]+4)/8.))
dark[nap]=0; sb=(np.abs(X[:,0])>50)&(X[:,1]<-3)&(X[:,2]<ez+4);  fw=(X[:,1]<-30)&(np.abs(X[:,0])<50)&(X[:,2]>np.interp(np.abs(X[:,0]),np.arange(0,37,4),zc)-7.); dark[fw]=1; yb=np.interp(X[:,2]-ez,[-6,0,8,16,24,32,42,56,72],[-25,-30,-40,-50,-55,-58,-65,-77,-91]); zo=(np.abs(X[:,0])>36)&(X[:,1]<52)&(X[:,2]<ez+66)&(X[:,2]>-40); inl=np.minimum(X[zo,1]-yb[zo],np.maximum(X[zo,2]-np.interp(X[zo,1],[-30,-12,-6,16],[ez-9,ez-9,20,20]),(X[zo,1]-np.interp(X[zo,2],[-22,-12,0,14,26],[52,40,27,17,8]))*.8)); dark[zo]=S_((inl+2.)/4.)*(~ear[zo])*(~nap[zo]); tw=zo&False; ab=tw; dark[tw|ab]=1; dark=sm(dark,45); rn=sm(rg.normal(0,1,len(X)),16); rn/=rn.std(); r2=sm(rg.normal(0,1,len(X)),90); r2/=r2.std(); dark=dark+np.clip(rn,-2,2)*.07+np.clip(r2,-2,2)*.07; hair=(dark>.45)&(pd>.8)
from scipy.sparse.csgraph import connected_components as CC
e_=ed[~hair[ed].any(1)]; _,l_=CC(coo_matrix((np.ones(len(e_)),(e_[:,0],e_[:,1])),(len(X),)*2),directed=False); big=np.bincount(l_[~hair]).argmax(); print("holes closed",((l_!=big)&~hair).sum()); sz=np.bincount(l_); hair|=(l_!=big)&(sz[l_]<9000)&~ear&~nap&~(zo&(dark<.3))
e_=ed[hair[ed].all(1)]; _,l_=CC(coo_matrix((np.ones(len(e_)),(e_[:,0],e_[:,1])),(len(X),)*2),directed=False); big=np.bincount(l_[hair]).argmax(); hair&=(l_==big); say("hair points",hair.sum(),"of",len(X))
# thickness of the combed hair
kh=kd; d,i=kd.query(X+N*3.,k=12,workers=-1); dn=np.einsum("nij,nj->ni",sv[i]-X[:,None],N); lat=np.linalg.norm(sv[i]-X[:,None]-dn[...,None]*N[:,None],axis=2); w=np.exp(-(lat/3.)**2)*(lum[i]<.3); th=(dn*w).sum(1)/np.maximum(w.sum(1),1e-4); ok=w.sum(1)>.2; th=np.where(ok,np.clip(th,1.,11.),5.); th=sm(th,300)
# potential: 0 at the hairline, 1 at the knot
K=np.array([0.,34.,0.]); tp=X[np.hypot(X[:,0],X[:,1]-K[1])<4]; K[2]=tp[:,2].max(); kn=N[np.argmin(np.linalg.norm(X-K,axis=1))]; kn=kn/np.linalg.norm(kn); dk=np.linalg.norm(X-K,axis=1); print("knot",K.round(1),"up",kn.round(2)); R0=11.
bd=(~hair)&(np.asarray(W@(hair*1.)).ravel()>0); L=diags(dg)-W; fix=(dk<R0)|(~hair); val=np.where(dk<R0,1.,0.); fr=np.flatnonzero(~fix); A=L.tocsr()[fr][:,fr].tocsc(); b=-(L.tocsr()[fr][:,np.flatnonzero(fix)]@val[fix]); ph=val.copy(); ph[fr]=splu(A).solve(b); say("potential",ph[fr].min().round(3),ph[fr].max().round(3))
# its gradient by local fit on the edges
gr=np.zeros((len(X),3)); ev=X[ed[:,1]]-X[ed[:,0]]; l2=(ev**2).sum(1); g_=ev*((ph[ed[:,1]]-ph[ed[:,0]])/np.maximum(l2,1e-6))[:,None]; [np.add.at(gr,ed[:,c],g_) for c in(0,1)]; gr-=N*(gr*N).sum(1,keepdims=True); gr/=np.linalg.norm(gr,axis=1,keepdims=True)+1e-9
back_=K-X; back_-=N*(back_*N).sum(1,keepdims=True); back_/=np.linalg.norm(back_,axis=1,keepdims=True)+1e-9; rt=cKDTree(X[bd]).query(X)[0]; comb=np.array([0,1.,.55])*np.ones((len(X),1)); comb-=N*(comb*N).sum(1,keepdims=True); comb/=np.linalg.norm(comb,axis=1,keepdims=True)+1e-9
gr=gr*.55+back_*.45; gr=sm(gr,60); gr/=np.linalg.norm(gr,axis=1,keepdims=True)+1e-9; edge=rt          # distance to the hairline
th=np.minimum(th*.8,5.2)*S_((edge+1.)/30.)+.22; print("thickness",np.percentile(th[hair],[5,50,95]).round(1))
# roots: even over the surface, thinner towards the hairline
fa=np.zeros(len(X)); ar=np.linalg.norm(np.cross(X[qq[:,2]]-X[qq[:,0]],X[qq[:,3]]-X[qq[:,1]]),axis=1)/2; pa=ar*hair[qq].all(1)*np.clip(.13+.87*S_((edge[qq].mean(1)+.2)/np.where((pd[qq].mean(1)<30)&(X[qq].mean(1)[:,1]>-18),2.5,6.)),0,1)*(1+1.1*np.exp(-((edge[qq].mean(1)-11)/9.)**2)); print("hair area cm2",(ar*hair[qq].all(1)).sum().round()/100)
def roots(n,p): f=rg.choice(len(qq),n,p=p/p.sum()); a,b_=rg.random((2,n,1)); Q=X[qq[f]]; return (Q[:,0]*(1-a)+Q[:,1]*a)*(1-b_)+(Q[:,3]*(1-a)+Q[:,2]*a)*b_
kx=cKDTree(X[hair|(edge<8)]); ix=np.flatnonzero(hair|(edge<8))
def look(P,k=4): d,i=kx.query(P,k=k,workers=-1); w=1/(d+.15)**2; w/=w.sum(1,keepdims=True); return ix[i],w
def trace(P0,step=2.4,M=110):
    P=P0.copy(); o=[P.copy()]; f=[]; done=np.zeros(len(P),bool)
    for k in range(M):
        i,w=look(P); g=(gr[i]*w[...,None]).sum(1); n_=(N[i]*w[...,None]).sum(1); p_=(ph[i]*w).sum(1); f.append(p_); dkn=np.linalg.norm(P-K,axis=1); done|=dkn<R0+1.5; mv=np.where(done[:,None],0,g*step); P=P+mv; i,w=look(P,3); c=(X[i]*w[...,None]).sum(1); nn=(N[i]*w[...,None]).sum(1); P=P-nn*((P-c)*nn).sum(1,keepdims=True); o.append(P.copy())
        if done.all(): break
    return np.stack(o,1),done
def resample(C,M):
    s=np.r_["1",np.zeros((len(C),1)),np.cumsum(np.linalg.norm(np.diff(C,axis=1),axis=2),1)]; L=s[:,-1]; t=np.linspace(0,1,M)**1.15; o=np.empty((len(C),M,3))
    for a in range(len(C)): u=np.maximum.accumulate(s[a]+np.arange(s.shape[1])*1e-7); o[a]=np.stack([np.interp(t*L[a],u,C[a][:,c]) for c in range(3)],1)
    return o,L
NS=int(sys.argv[4]) if len(sys.argv)>4 else 90000; M=26; P0=roots(NS,pa); C,dn_=trace(P0); say("traced",C.shape,"arrived",dn_.mean().round(3)); C=C[dn_]; C,L=resample(C,M); NS=len(C)
# clumps: every hair leans to one of its neighbours, more on the way: combed streaks
nc=1500; ci=rg.choice(NS,nc,replace=False); mid=C[:,M//3]; kc=cKDTree(C[ci][:,M//3]); dd,cc=kc.query(mid,k=3); pick=cc[np.arange(NS),rg.choice(3,NS,p=[.75,.18,.07])]; G=C[ci][pick]; u=np.linspace(0,1,M); kcl=np.interp(u,[0,.12,.45,.85,1],[0,.18,.52,.55,.2])[None]*rg.uniform(.35,1.,(NS,1))
# nearest point of the clump's line, not the same share of length
T_=np.empty_like(C)
for a in range(M): dd=((G-C[:,a:a+1])**2).sum(2); j=dd.argmin(1); T_[:,a]=G[np.arange(NS),j]
off=T_-C; ln=np.linalg.norm(off,axis=2,keepdims=True); off*=np.minimum(1,5./np.maximum(ln,1e-6)); C=C+off*kcl[...,None]
# height over the scalp: who begins in front lies on top
i,w=look(C.reshape(-1,3)); nn=(N[i]*w[...,None]).sum(1).reshape(NS,M,3); tt=(th[i]*w).sum(1).reshape(NS,M); ba=(X[i]*w[...,None]).sum(1).reshape(NS,M,3); C=C-nn*((C-ba)*nn).sum(2,keepdims=True); i0,w0=look(C[:,0]); pr=(ph[i0]*w0).sum(1); s=L[:,None]*(np.linspace(0,1,M)**1.15)[None]; lev=np.clip(1-pr*.95+rg.normal(0,.13,NS),.04,1.02); clh=rg.normal(0,.10,nc)[pick]; H=tt*(lev+clh)[:,None]*(1-np.exp(-s/np.interp(edge[i0[:,0]],[0,10,30],[9.,6.,3.5])[:,None])); wav=rg.normal(0,1,(NS,7)); wv=np.stack([np.interp(u*6,np.arange(7),wav[a]) for a in range(NS)])*.22*np.minimum(s/20,1); fl=(rg.random(NS)<.006); H=np.maximum(H+wv,.05)+fl[:,None]*np.abs(np.stack([np.interp(u*3,np.arange(4),x) for x in rg.normal(0,1,(NS,4))]))*3.2*np.sin(np.pi*u)[None]
side=np.cross(nn,np.gradient(C,axis=1)); side/=np.linalg.norm(side,axis=2,keepdims=True)+1e-9; lw=np.stack([np.interp(u*5,np.arange(6),x) for x in rg.normal(0,1,(NS,6))])*.28*np.minimum(s/15,1)*(1+fl[:,None]*7); C=C+nn*H[...,None]+side*lw[...,None]; C[:,0]-=nn[:,0]*.4
# into the knot: round off and go up through the band
E1=C[:,-1]; rad=E1-K; rad-=kn*(rad@kn)[:,None]; rad/=np.linalg.norm(rad,axis=1,keepdims=True)+1e-9; rr=6.8*np.sqrt(rg.uniform(.35,1.,NS)); up1=K+kn*3.5+rad*(rr+2.2)[:,None]; up2=K+kn*(8.+rg.uniform(0,1,NS))[:,None]+rad*rr[:,None]; up3=K+kn*(17.)+rad*(rr*.92)[:,None]; C=np.concatenate([C[:,:-1],up1[:,None]*.5+C[:,-2:-1]*.5*1+kn*1.2,up1[:,None],up2[:,None],up3[:,None]],1); M=C.shape[1]; C[:,3:-1]=.5*C[:,3:-1]+.25*(C[:,2:-2]+C[:,4:]); say("combed",C.shape)
# the knot itself: hair wound round its foot, over a full core
nk=16000; t=np.linspace(0,1,34); w0=rg.uniform(0,2*np.pi,nk); a0=rg.uniform(0,2*np.pi,nk); rm=np.sqrt(rg.uniform(.30,1,nk)); e1=np.cross(kn,[1,0,0]); e1/=np.linalg.norm(e1); e2=np.cross(kn,e1); turn=rg.uniform(1.0,1.7,nk); th_=w0[:,None]+turn[:,None]*2*np.pi*t[None]; al=a0[:,None]+1.1*t[None]*2*np.pi*.55; Ra,rb_,rz=5.6,6.2,9.; cl=np.round(a0/(2*np.pi)*15)/15*2*np.pi; al=al*.45+(cl[:,None]+1.1*t[None]*2*np.pi*.55)*.55; rho=Ra+rm[:,None]*rb_*np.cos(al)+rg.normal(0,.12,(nk,1)); hz=20.+rm[:,None]*rz*np.sin(al); B=K+kn*hz[...,None]+rho[...,None]*(np.cos(th_)[...,None]*e1+np.sin(th_)[...,None]*e2)
# fine short hairs of the hairline
bp=X[bd]; nb=2400; fi=np.flatnonzero(hair&(edge<5.)); Q=X[rg.choice(fi,nb)]+rg.normal(0,.4,(nb,3)); keep=(Q[:,2]>ez-20)|(Q[:,1]>35); Q=Q[keep]; nb=len(Q); i,w=look(Q); g=(gr[i]*w[...,None]).sum(1); nn=(N[i]*w[...,None]).sum(1); c=(X[i]*w[...,None]).sum(1); Q=Q-nn*((Q-c)*nn).sum(1,keepdims=True); Lb=rg.gamma(4.,3.2,nb).clip(4,28); sd=np.cross(nn,g); an=rg.normal(0,.20,nb)[:,None]; g=g*np.cos(an)+sd*np.sin(an); t=np.linspace(0,1,12)[None,:,None]; cv=rg.normal(0,.12,nb)[:,None,None]; BB=Q[:,None]+Lb[:,None,None]*(g[:,None]*t+sd[:,None]*t**2*cv+nn[:,None]*(t*.10+np.sin(t*2.6)*.05)); ii,w=look(BB.reshape(-1,3)); c=(X[ii]*w[...,None]).sum(1); n_=(N[ii]*w[...,None]).sum(1); p=BB.reshape(-1,3); hgt=((p-c)*n_).sum(1); p=p+n_*np.maximum(.12-hgt,0)[:,None]; BB=p.reshape(BB.shape)
SW=[]
for sd in(1,-1):
    xs,zt=X[:,0]*sd,X[:,2]; tt_=np.clip((ez+2-zt)/(28.),0,1); yc=-13.5-3.5*tt_; wd=np.interp(tt_,[0,.5,1],[11.5,8,3.5]); k=(xs>55)&(zt<ez+9)&(zt>ez-26)&(pd>2.)&(np.abs(X[:,1]-yc)<wd); idx=np.flatnonzero(k); p=(1-.9*tt_[idx]**1.5)*np.clip((wd[idx]-np.abs(X[idx,1]-yc[idx]))/5.,.03,1); n=3000; j=rg.choice(idx,n,p=p/p.sum()); Q=X[j]+rg.normal(0,.5,(n,3)); nn=N[j]; c=X[j]; Q=Q-nn*((Q-c)*nn).sum(1,keepdims=True); g=np.array([0,.45,-1.])+rg.normal(0,.14,(n,3)); g=g-nn*(g*nn).sum(1,keepdims=True); g/=np.linalg.norm(g,axis=1,keepdims=True); Lw_=rg.uniform(4,9,n)*(1-.45*tt_[j]); t=np.linspace(0,1,12)[None,:,None]; SW.append(Q[:,None]+Lw_[:,None,None]*(g[:,None]*t+nn[:,None]*(.14*t+.05*np.sin(3*t))))
SW=np.concatenate(SW); i,w=look(SW.reshape(-1,3)); kx2=cKDTree(X); d,i=kx2.query(SW.reshape(-1,3),k=3); c=X[i].mean(1); n_=N[i].mean(1); p=SW.reshape(-1,3); p=p+n_*np.maximum(.15-((p-c)*n_).sum(1),0)[:,None]; SW=p.reshape(SW.shape)
np.savez(out_,edge=edge[i0[:,0]].astype(np.float32),side=SW.astype(np.float32),hair=C.astype(np.float32),knot=B.astype(np.float32),baby=BB.astype(np.float32),K=K,kn=kn,e1=e1,e2=e2); ty=np.zeros(len(XA),np.float32); ty[reg]=np.clip(S_((edge*hair-2.5)/9.),0,1); np.save("d/scalp.npy",ty); say("done")
