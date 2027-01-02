"""dense.py NAME : Catmull-Clark of the skin, three times, as a matrix; what the scan has more is laid on along the normal -> d/NAME_dense.npz"""
import sys,numpy as np,time; from scipy.sparse import coo_matrix,identity,vstack; from scipy.spatial import cKDTree; from PIL import Image
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); T0=time.time(); n_=sys.argv[1]; b=np.load("d/base.npz"); F,FT,T,M=b["F"],b["FT"],b["T"].astype(float),b["M"]; mats=[str(m) for m in b["mats"]]; sk=np.isin(M,[mats.index("M_Face"),mats.index("M_BackHead")]); back=(M[sk]==mats.index("M_BackHead")); q,ft=F[sk],FT[sk]
used=np.unique(q[q>=0]); mp=np.full(len(b["n"]),-1); mp[used]=np.arange(len(used)); faces=np.where(q>=0,mp[np.maximum(q,0)],-1); uv=T[np.maximum(ft,0)]
def step(nv,f,uv,bk):
    """f: quads with -1 for triangles; returns matrix, new quads, their corner uv"""
    k=(f>=0).sum(1); nf=len(f); r=np.repeat(np.arange(nf),4).reshape(-1,4); ok=f>=0; Fp=coo_matrix(((1./k)[r[ok]],(r[ok],f[ok])),(nf,nv)).tocsr()
    nx=np.where(np.arange(4)[None]+1<k[:,None],np.arange(4)[None]+1,0); a=f; b_=np.take_along_axis(f,nx,1); e=np.stack([np.minimum(a,b_),np.maximum(a,b_)],-1)[ok]; fe=r[ok]; key=e[:,0].astype(np.int64)*nv+e[:,1]; uk,iv,ct=np.unique(key,return_inverse=True,return_counts=True); ne=len(uk); ea,eb=uk//nv,uk%nv; bd=ct==1; i=np.arange(ne)
    mid=coo_matrix((np.full(2*ne,.5),(np.r_[i,i],np.r_[ea,eb])),(ne,nv)).tocsr(); EF=coo_matrix((1./ct[iv],(iv,fe)),(ne,nf)).tocsr(); w=np.where(bd,1.,.5); D=lambda x:coo_matrix((x,(np.arange(len(x)),np.arange(len(x)))),(len(x),)*2).tocsr(); Ep=D(w)@mid+D(1-w)@(EF@Fp)
    val=np.bincount(np.r_[ea,eb],minlength=nv).astype(float); VF=coo_matrix((np.ones(ok.sum()),(f[ok],r[ok])),(nv,nf)).tocsr(); nF=np.asarray(VF.sum(1)).ravel(); VE=coo_matrix((np.ones(2*ne),(np.r_[ea,eb],np.r_[i,i])),(nv,ne)).tocsr(); I=identity(nv,format="csr"); Vi=D(1/np.maximum(val,1)**1/np.maximum(nF,1))@(VF@Fp)+D(2/np.maximum(val,1)**2)@(VE@mid)+D((val-3)/np.maximum(val,1))@I
    isb=np.zeros(nv,bool); isb[np.r_[ea[bd],eb[bd]]]=1; bi=i[bd]; VB=coo_matrix((np.ones(2*len(bi)),(np.r_[ea[bd],eb[bd]],np.r_[bi,bi])),(nv,ne)).tocsr(); nb=np.maximum(np.asarray(VB.sum(1)).ravel(),1); Vb=.5*I+D(.5/nb)@(VB@mid); Vp=D(1.-isb)@Vi+D(1.*isb)@Vb; A=vstack([Vp,Ep,Fp]).tocsr()
    eid=np.full(f.shape,-1); eid[ok]=iv; pv=np.where(np.arange(4)[None]>0,np.arange(4)[None]-1,k[:,None]-1); pe=np.take_along_axis(eid,pv,1); nq=np.stack([f,nv+eid,np.repeat((nv+ne+np.arange(nf))[:,None],4,1),nv+pe],-1)[ok]; un=np.take_along_axis(uv,nx[...,None],1); up=np.take_along_axis(uv,pv[...,None],1); ce=(uv*ok[...,None]).sum(1)/k[:,None]; nu=np.stack([uv,(uv+un)/2,np.repeat(ce[:,None],4,1),(uv+up)/2],2)[ok]; return A,nq,nu,np.repeat(bk,k),A.shape[0]
nv=len(used); S=identity(nv,format="csr"); f,u,bk=faces,uv,back
for l in range(3): A,f,u,bk,nv=step(nv,f,u,bk); S=(A@S).tocsr(); print("level",l+1,nv,len(f),"row sums",S.sum(1).min().round(4),S.sum(1).max().round(4),round(time.time()-T0),"s")
h=np.load(f"d/{n_}_head.npz"); z=np.load(f"d/{n_}_fit.npz"); V=h["v"].astype(float)[used]; X=S@V; tri=np.r_[f[:,[0,1,2]],f[:,[0,2,3]]]
def nrm(X): e=np.cross(X[tri[:,1]]-X[tri[:,0]],X[tri[:,2]]-X[tri[:,0]]); N=np.stack([np.bincount(tri.ravel(),np.repeat(e[:,c],3),len(X)) for c in range(3)],1); return N/(np.linalg.norm(N,axis=1,keepdims=True)+1e-12)
N=nrm(X); sg=-np.sign(N[np.argmin(X[:,1]+1e3*(np.abs(X[:,0])>2)),1]); N*=sg; kd=cKDTree(z["sv"]); sv,sn=z["sv"].astype(float),z["sn"].astype(float); d,i=kd.query(X,k=10,workers=-1); w=np.exp(-(d/np.maximum(d[:,:1]+.25,.35))**2)*(np.einsum("nij,nj->ni",sn[i],N)>.35); sw=w.sum(1); dn=(np.einsum("nij,nj->ni",sv[i]-X[:,None],N)*w).sum(1)/np.maximum(sw,1e-6); ok=(sw>1e-3)&(np.abs(dn)<3.)
lin=z['lin'][used]; out=(S@(~lin).astype(float))>.97; vv=V; dq=np.zeros(len(V)); dq[lin]=cKDTree(V[~lin]).query(V[lin])[0]; deep=S@dq; rimd=cKDTree(X[~out]).query(X)[0]; ML=h["ML"]; x,y,zz=X.T; mo=ML[[13,14]].mean(0); ez=h["ball"][:,2].mean()
ok&=out; conf=ok*1.; conf*=S_((zz-(ML[152,2]-24))/12.); conf*=S_((rimd-.6)/2.2)
# edges of the lids and the parting of the lips stay as they are
for a in(*h["up"],*h["lo"]): conf*=S_((cKDTree(a).query(X)[0]-.7)/1.1)
conf*=1-np.exp(-(((zz-np.interp(x,ML[[78,80,13,310,308]][:,0],ML[[78,80,13,310,308]][:,2]))/.8)**2))*(np.abs(x)<30)*(y<mo[1]+14)
# how much noise of painted hair has to go: brows, lower lashes, upper lip, temple, scalp
from scipy.sparse import diags
ed=np.unique(np.sort(np.r_[f[:,[0,1]],f[:,[1,2]],f[:,[2,3]],f[:,[3,0]]],1),axis=0); W=coo_matrix((np.ones(2*len(ed)),(np.r_[ed[:,0],ed[:,1]],np.r_[ed[:,1],ed[:,0]])),(len(X),)*2).tocsr(); dg=np.asarray(W.sum(1)).ravel()
def smooth(a,m,it): 
    num,den=a*m,m.copy()
    for _ in range(it): num=.5*num+.5*(W@num)/dg; den=.5*den+.5*(W@den)/dg
    return num/np.maximum(den,1e-5)*np.minimum(den*2,1)
rgh=np.zeros(len(X)); 
for I in((46,53,52,65,55,107,66,105,63,70),(276,283,282,295,285,336,296,334,293,300)): dd=cKDTree(np.r_[ML[list(I)],(ML[list(I[:5])]+ML[list(I[5:][::-1])])/2]).query(X)[0]; rgh=np.maximum(rgh,2*S_((13-dd)/6.))
for a in h["lo"]: dd=cKDTree(a-[0,0,1.8]).query(X)[0]; rgh=np.maximum(rgh,1.2*S_((5.5-dd)/2.5)*(y<h["ball"][0,1]))
rgh=np.maximum(rgh,2.*S_((1.75-np.hypot((x-mo[0])/29.,(zz-mo[2]-10)/8.5))/.5)*(zz>ML[0,2]+1)*(y<0)); rgh=np.maximum(rgh,2.*S_((np.abs(x)-44)/8.)*S_((y+70)/10)); rgh=np.maximum(rgh,2*S_((zz-ez-45)/12.)); rgh=np.maximum(rgh,2*S_((zz-ez-22)/8.)*(y<20)); jz=np.interp(y,[ML[152,1],0.,40.],[ML[152,2],-14.,-26.]); rgh=np.maximum(rgh,2.*S_((jz+5-zz)/7.)); conf=conf*(1-S_((jz-2-zz)/8.)); rgh=np.maximum(rgh,1.*S_((mo[2]-20-zz)/8.)); rgh=np.maximum(rgh,2*S_((y+10)/15.)*S_((8-zz)/12.)); 
uz=np.zeros(len(X))
for c in h['ball']: uz=np.maximum(uz,S_((1.55-np.hypot((x-c[0]*.95)/21.,(zz-(c[2]-18.5))/11.))/.6)*(y<-40))
rgh=np.maximum(rgh,2*uz); conf=conf*(1-.6*uz)
for a in h['up']: dd=cKDTree(a).query(X)[0]; rgh=np.maximum(rgh,1.15*S_((4.-dd)/1.2)*(zz>ez-2))
fe=np.min([np.hypot((x-c[0])/20.,(zz-c[2]-1)/11.) for c in h['ball']],0); fn=np.hypot(x/20.,(zz-ML[1,2]-1)/18.); fm=np.hypot((x-mo[0])/30.,(zz-mo[2])/13.); earz=(np.abs(x)>76)&(np.abs(y)<34); conf=conf*np.where(earz,.0,1.); kp=np.maximum.reduce([S_((1.35-fe)/.45),S_((1.35-fn)/.45),S_((1.35-fm)/.45)])*(y<0); wide=(1-kp)*(~earz); rgh=np.maximum(rgh,2*wide); conf=conf*(1-.75*wide)
sp=np.maximum(S_((1.5-np.hypot((np.abs(x-mo[0])-30)/9.,(zz-mo[2]-7)/8.))/.6),S_((1.5-np.hypot((np.abs(x)-17)/5.,(zz-ez+10)/5.5))/.6))*(y<-40); rgh=np.maximum(rgh,2*sp); conf=conf*(1-.85*sp)
rgh=np.clip(rgh,.25,2)
for a in range(4): rgh=(W@rgh)/dg
L=[smooth(dn,conf,k) for k in(3,40,420)]; D=np.where(rgh<1,L[0]*(1-rgh)+L[1]*rgh,L[1]*(2-rgh)+L[2]*(rgh-1)); D[~out]*=.0; print("laid on mm",np.percentile(D[out],[1,10,50,90,99]).round(2),round(time.time()-T0),"s")
Xr=S@b["n"][used]; md=cKDTree(Xr).query(Xr*[-1,1,1],workers=-1)[1]; D=D*.6+D[md]*.4
cz=ML[152,2]; e2=lambda a,w:np.exp(-.5*(a/w)**2); fr_=S_((-8-y)/22.)
zl=cz-40.; up_=np.where(zz>zl,6.5,11.); lar=e2(x,7.2)*np.exp(-.5*((zz-zl)/up_)**2); notch=e2(x,2.6)*e2(zz-zl-7.5,3.)*.9; D=D+fr_*(6.4*lar-notch+1.3*e2(x,9)*e2(zz-zl+21,5.)-1.0*(e2(np.abs(x)-17,5.)*e2(zz-zl+6,20.)))          # shield cartilage with its notch, the ring under it, hollows beside
for sd in(1,-1):          # the muscle from behind the ear to the breast bone
    t=np.clip((-34-zz)/(-34-(cz-88)),0,1); xm=sd*(66-54*t**1.15); w_=np.interp(t,[0,.5,1],[9.,8.,5.]); sid=S_((8-y+30*(1-t))/18.); D=D+1.9*np.exp(-.5*((x-xm)/w_)**2)*sid*S_(t/.25)*S_((1.0-t)/.12+.4)*(y<30)
S.data=S.data.astype(np.float32); np.savez(f"d/{n_}_dense.npz",data=S.data,ind=S.indices.astype(np.int32),ptr=S.indptr.astype(np.int32),shape=S.shape,q=f.astype(np.int32),uv=u.astype(np.float32),back=bk,used=used,D=D.astype(np.float32),sg=sg,rest=Xr.astype(np.float32),deep=deep.astype(np.float32),X=(X+N*D[:,None]).astype(np.float32),out=out)
z=dict(z); X2=X+N*D[:,None]; np.savez("d/tmp2.npz",X=X2.astype(np.float32),tri=tri.astype(np.int32))
