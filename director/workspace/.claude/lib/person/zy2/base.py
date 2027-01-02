"""base.py : the clean head (ICT FaceKit, MIT) in mm: x to his left, y back, z up; split into skin and inner parts; 478 landmarks on it -> d/base.npz"""
import sys,numpy as np; sys.path[:0]=["/home/ec2-user/lab"]; from ras import raster; from PIL import Image; from lm import detect
Z=np.load("/home/ec2-user/lab/ict.npz",allow_pickle=True); mm=lambda a:np.stack([a[...,0],-a[...,2],a[...,1]],-1).astype(np.float64)*10
n,E,I=mm(Z["n"]),mm(Z["E"]),mm(Z["I"]); F,M,T,FT=Z["F"].astype(int),Z["M"],Z["T"],Z["FT"].astype(int); mats=[str(m) for m in Z["mats"]]; print("quads" , (F[:,3]<0).sum(),"E max",np.abs(E).max((1,2)).round(1)[:12],"I",np.abs(I).max((1,2)).round(1)[:12])
sk=np.isin(M,[mats.index("M_Face"),mats.index("M_BackHead")]); q=F[sk]; tr=np.concatenate([q[:,[0,1,2]],q[:,[0,2,3]]]); tr=tr[(tr>=0).all(1)]
def light(V,t,W=1100,a=0.,dark=True):
    R=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]]); w=V@R.T; k=W/330.; cz=(V[t].reshape(-1,3)[:,2].max()-150); P=np.c_[w[:,0]*k+W/2,W/2-(w[:,2]-cz)*k,w[:,1]]; D,J,B=raster(P,t.astype(np.int64),W,W); h=J>=0; e=np.cross(V[t[:,1]]-V[t[:,0]],V[t[:,2]]-V[t[:,0]]); N=np.zeros_like(V); [np.add.at(N,t[:,c],e) for c in range(3)]; N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-9; nn=(N[t[J[h]]]*B[h][...,None]).sum(1)@R.T; s=np.sign(-nn[:,1]); s[s==0]=1; nn*=s[:,None]; l=np.array([-.35,-.75,.55]); l/=np.linalg.norm(l); o=np.zeros((W,W,3))+.35; c=(.15+.8*np.clip(nn@l,0,1))[:,None]*np.array([.95,.75,.64]); o[h]=c; return o,J,B,P
if __name__=="__main__":
    ey=np.isin(M,[mats.index(m) for m in("M_ScleraLeft","M_ScleraRight","M_IrisLeft","M_IrisRight")]); qe=F[ey]; te=np.concatenate([qe[:,[0,1,2]],qe[:,[0,2,3]]]); te=te[(te>=0).all(1)]; al=np.concatenate([tr,te]); o,J,B,P=light(n,al); ir=np.isin(M,[mats.index("M_IrisLeft"),mats.index("M_IrisRight")]); ui=np.zeros(len(n),bool); ui[np.unique(F[ir])]=1; m=(J>=len(tr)); o[m]=.85; c=[n[np.unique(F[M==mats.index(x)])] for x in("M_IrisLeft","M_IrisRight")]; yy,xx=np.mgrid[:1100,:1100]
    for a in c: p=P[np.unique(F[M==mats.index("M_IrisLeft" if a[:,0].mean()>0 else "M_IrisRight")])]; cx,cy=p[:,0].mean(),p[:,1].mean(); o[m&(np.hypot(xx-cx,yy-cy)<6.2*1100/330)]=.08
    im=Image.fromarray((np.clip(o,0,1)*255).astype(np.uint8)); im.save("/tmp/cg/z/base.png"); L=detect(im); print("landmarks",None if L is None else L.shape); x,y=np.clip(L[:,0].astype(int),0,1099),np.clip(L[:,1].astype(int),0,1099); _,J2,B2,_=light(n,tr); ti=J2[y,x]; print("off the skin",np.flatnonzero(ti<0)); np.savez("d/base.npz",n=n,E=E,I=I,ex=Z["ex"],F=F,M=M,mats=mats,T=T,FT=FT,q=q,tr=tr,lt=ti,lb=B2[y,x])
    im.resize((600,600)).save("/tmp/cg/z/base.jpg",quality=85)
    # what can be seen from outside at all (eyes in place): the rest is lining and only follows
    seen=np.zeros(len(n)); k=900/330.
    en=np.cross(n[tr[:,1]]-n[tr[:,0]],n[tr[:,2]]-n[tr[:,0]]); so=np.sign(en[np.argmin(n[tr].mean(1)[:,1]+1e3*(np.abs(n[tr].mean(1)[:,0])>3))][1])*-1; en=en*so
    for a in np.radians(np.arange(0,360,20)):
        for e in np.radians([-50,-20,0,25,60]):
            Ra=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]]); Re=np.array([[1,0,0],[0,np.cos(e),-np.sin(e)],[0,np.sin(e),np.cos(e)]]); w=(n@Ra.T)@Re.T; P=np.c_[w[:,0]*k+450,450-w[:,2]*k,w[:,1]]; _,J,_=raster(P,al.astype(np.int64),900,900); u,ct=np.unique(J[(J>=0)&(J<len(tr))],return_counts=True); fw=((en[u]@Ra.T)@Re.T)[:,1]<0; u,ct=u[fw],ct[fw]; np.add.at(seen,tr[u].ravel(),np.repeat(ct,3))
    sk_=np.unique(tr); print("skin",len(sk_),"never seen",(seen[sk_]<4).sum()); np.save("d/seen.npy",seen)
    # inside of the nostrils: what looks at another wall close by
    V=n; vnn=np.stack([np.bincount(tr.ravel(),np.repeat(en[:,c],3),len(V)) for c in range(3)],1); vnn/=np.linalg.norm(vnn,axis=1,keepdims=True)+1e-12; tip=V[tr[ti[1]]].mean(0); bx=lambda P,m:(np.abs(P[:,0])<22+m)&(P[:,2]>tip[2]-16-m)&(P[:,2]<tip[2]+35+m)&(P[:,1]<tip[1]+60)&(P[:,1]>tip[1]-9)
    cand=np.flatnonzero(bx(V,0)&np.isin(np.arange(len(V)),sk_)); tc=V[tr].mean(1); tt=tr[bx(tc,4)]; a_,e1,e2=V[tt[:,0]],V[tt[:,1]]-V[tt[:,0]],V[tt[:,2]]-V[tt[:,0]]; ins=np.zeros(len(cand))
    for j_,c in enumerate(cand):
        hit=0
        for dv in ((0,0,0),(.25,0,0),(-.25,0,0),(0,0,.25),(0,0,-.25)):
            d=vnn[c]+np.array(dv); d/=np.linalg.norm(d); o_=V[c]+vnn[c]*.12; p=np.cross(d,e2); de=(e1*p).sum(1); iv=1/np.where(np.abs(de)<1e-9,1e9,de); s_=o_-a_; u=(s_*p).sum(1)*iv; q_=np.cross(s_,e1); v_=(q_@d)*iv; t_=(e2*q_).sum(1)*iv; k_=(u>=0)&(v_>=0)&(u+v_<=1)&(t_>.05)&(t_<14); hit+=k_.any()
        ins[j_]=hit
    nin=cand[ins>=4]; side=np.abs(V[nin,0])>1.5; nin=nin[side&(V[nin,2]<tip[2]+30)]; print("inside of the nose",len(nin),V[nin].min(0).round(1),V[nin].max(0).round(1)); seen[nin]=0; np.save("d/seen.npy",seen)
