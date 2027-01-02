"""eyes.py NAME : eyeballs of true size set behind the lids, lids laid on them, lid edges, blink that closes -> d/NAME_head.npz"""
import sys,numpy as np; sys.path[:0]=["/home/ec2-user/lab","."]; from ras import raster; from scipy.spatial import cKDTree; import scipy.ndimage as nd
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); n_=sys.argv[1]; z=np.load(f"d/{n_}_fit.npz"); b=np.load("d/base.npz"); V=z["v"].copy(); Y=z["Y"]; E=b["E"].copy(); ex=[str(x) for x in b["ex"]]; tr,F,M=b["tr"],b["F"],b["M"]; mats=[str(m) for m in b["mats"]]; ML=(V[tr[b["lt"]]]*b["lb"][...,None]).sum(1); inb=z["lin"][tr[b["lt"]]].any(1)&np.isfinite(Y).all(1); inb[468:]=False; ML[inb]=Y[inb]; print("marks taken from the scan",inb.sum()); R=12.9; RI=6.0; GAP=.28
LID=[(np.array([33,7,163,144,145,153,154,155,133]),np.array([33,246,161,160,159,158,157,173,133])),(np.array([263,249,390,373,374,380,381,382,362]),np.array([263,466,388,387,386,385,384,398,362]))]          # his right, his left: lower, upper
skin=np.unique(tr); B=[]
for j,(lo,up) in enumerate(LID):
    ir=Y[468+5*j]; p=np.r_[ML[lo[1:-1]],ML[up[1:-1]]]; cx=ir[0]; cz=ir[2]; w=(ML[lo[4]][2]+ML[up[4]][2])/2; d=(R+GAP)**2-(p[:,0]-cx)**2-(p[:,2]-cz)**2; cy=np.median(p[:,1]+np.sqrt(np.maximum(d,1))); B.append([cx,cy,cz]); print("eye",j,"iris at",ir.round(1),"lids",ML[lo[4]][2].round(1),ML[up[4]][2].round(1),"width",np.ptp(ML[np.r_[lo,up]][:,0]).round(1),"open",(ML[up[4]]-ML[lo[4]])[2].round(1),"centre",np.round(B[-1],1))
B=np.array(B); B[:,1]=B[:,1].mean(); m=(np.abs(B[0,0])+np.abs(B[1,0]))/2; print("half distance of the eyes",m.round(2))
def lay(V,c,amount=1.):          # nothing of the skin inside the ball; close to it the skin slides on it
    d=V-c; r=np.linalg.norm(d,axis=1); near=np.zeros(len(V),bool); near[skin]=1; near&=(r<R+9)&(d[:,1]<2)&(r>R-7); k=near&(r<R+GAP+.8); nr=R+GAP+.8*np.exp(np.minimum((r-R-GAP-.8)/.8,0)); o=V.copy(); o[k]=c+d[k]/r[k][:,None]*(r[k]+(nr[k]-r[k])*amount)[:,None]; return o
# lids are drawn to the ball where they hang in front of it
for j,(lo,up) in enumerate(LID):
    cu=np.r_[ML[lo],ML[up][::-1]]; d=V-B[j]; r=np.linalg.norm(d,axis=1); ds=cKDTree(ML[np.r_[lo[1:-1],up[1:-1]]]).query(V)[0]; w=np.exp(-(ds/3.2)**2); w[~np.isin(np.arange(len(V)),skin)]=0; ex_=np.clip(r-(R+GAP+.15),0,3.)*(d[:,1]<0); V=V-(d/r[:,None])*(ex_*w*.9)[:,None]; V=lay(V,B[j])
def ballmesh(c,r,m=160,k=220): th=np.linspace(0,np.pi*.6,m); ph=np.linspace(0,2*np.pi,k,endpoint=False); A,C=np.meshgrid(th,ph,indexing="ij"); P=c+r*np.stack([np.sin(A)*np.cos(C),-np.cos(A),np.sin(A)*np.sin(C)],-1).reshape(-1,3); i=np.arange(m*k).reshape(m,k); q=np.roll(i,-1,1); return P,np.concatenate([np.stack([i[:-1],i[1:],q[1:]],-1).reshape(-1,3),np.stack([i[:-1],q[1:],q[:-1]],-1).reshape(-1,3)])
def edges(V):
    o=[]; K=24
    for c in B:
        P,f=ballmesh(c,R); Q=np.r_[V,P]; T=np.r_[tr,f+len(V)]; W,H=int(44*K),int(30*K); D,I,_=raster(np.c_[(Q[:,0]-c[0]+22)*K,(c[2]+15-Q[:,2])*K,Q[:,1]].astype(float),T.astype(np.int64),W,H); m=I>=len(tr); l,n=nd.label(m); s=np.bincount(l.ravel()); s[0]=0; m=nd.binary_fill_holes(l==s.argmax()); ys,xs=np.where(m); cx=np.arange(xs.min(),xs.max()+1); u=np.array([ys[xs==x].min() for x in cx]); w=np.array([ys[xs==x].max() for x in cx]); gx=cx/K-22+c[0]; fz=lambda a:nd.gaussian_filter1d(c[2]+15-a/K,8); t=np.linspace(0,1,64); t=.5-.5*np.cos(np.pi*t); x=gx[0]+(gx[-1]-gx[0])*t; c3=[]
        for a,s_ in((u-.5,1),(w+.5,-1)):
            zz=np.interp(x,gx,fz(a)); y=np.array([next((D[int((c[2]+15-zq-s_*g)*K),int((xq-c[0]+22)*K)] for g in np.arange(.15,2.5,.15) if 0<=I[int((c[2]+15-zq-s_*g)*K),int((xq-c[0]+22)*K)]<len(tr)),c[1]-R) for xq,zq in zip(x,zz)]); y=nd.gaussian_filter1d(nd.median_filter(y,7),2); c3.append(np.c_[x,y,zz])
        o.append(c3); print("   opening",np.ptp(gx).round(1),"x",(c3[0][:,2]-c3[1][:,2]).max().round(1),"iris above lower lid",(c[2]-np.interp(c[0],x,c3[1][:,2])).round(1),"upper lid over centre",(np.interp(c[0],x,c3[0][:,2])-c[2]).round(1),"tilt",((c3[0][-1]-c3[0][0])[2]*np.sign(c[0])).round(1))
    return o
ED=edges(V)
# blink: what the scan's blink leaves open is added near the edge
J=ex.index; uq=skin
for j,(nm,c) in enumerate(zip(("eyeBlink_R","eyeBlink_L"),B)):
    k=J(nm); u,l=ED[j]; kd=cKDTree(V[skin]); mv=lambda C:(lambda d,i:(lambda w:C+(E[k][skin][i]*w[...,None]).sum(1)/w.sum(1,keepdims=True))(1/(d+.15)**2))(*kd.query(C,k=4))
    for it in range(4):
        u2,l2=mv(u),mv(l); gap=np.interp(u[:,0],u2[:,0],u2[:,2])-np.interp(u[:,0],l2[:,0],l2[:,2]); g0=gap.max() if it==0 else g0; d=cKDTree(u).query(V)[0]; w=S_((10.-d)/9.)*(V[:,2]>np.interp(V[:,0],u[:,0],u[:,2])-3.)*(V[:,1]<c[1]+2)*(np.abs(V[:,0]-c[0])<18); w[~np.isin(np.arange(len(V)),skin)]=0; E[k][:,2]-=w*np.maximum(np.interp(V[:,0],u[:,0],nd.gaussian_filter1d(gap,2),left=0,right=0)+.05,0)
    u2,l2=mv(u),mv(l); print("blink",nm,"was open",g0.round(1),"now",(np.interp(u[:,0],u2[:,0],u2[:,2])-np.interp(u[:,0],l2[:,0],l2[:,2])).max().round(2))
# teeth behind the lips
gt={}
for nm in("M_Teeth","M_GumsTongue"): u=np.unique(F[M==mats.index(nm)]); gt[nm]=u[u>=0]
mo=ML[[13,14]].mean(0); tg=np.concatenate(list(gt.values())); lin_=z["lin"]; fo=skin[(~lin_[skin])&(V[skin][:,1]<20)&(np.abs(V[skin][:,2]-mo[2])<70)]; kx=cKDTree(V[fo][:,[0,2]])
tt=gt["M_Teeth"]; front=V[tt][np.abs(V[tt][:,0])<10][:,1].min(); V[tg,0]=mo[0]+(V[tg,0]-mo[0])*.86
for it in range(8):
    d,i=kx.query(V[tg][:,[0,2]],k=5); cl=V[tg][:,1]-V[fo][i][...,1].max(1); bad=np.percentile(cl,1.); 
    if bad>2.2: break
    side=np.abs(V[tg,0]-mo[0]); V[tg,1]+=min(2.4-bad,2.)*.5; V[tg,0]=mo[0]+(V[tg,0]-mo[0])*.97
print("gums behind the skin mm",bad.round(1)); t=gt["M_Teeth"]; fr=V[t][np.abs(V[t][:,0]-mo[0])<12]; print("lips at",mo.round(1),"lip inner y",ML[13,1].round(1),"teeth front y",fr[:,1].min().round(1),"teeth z",fr[:,2].min().round(1),fr[:,2].max().round(1))
np.savez(f"d/{n_}_head.npz",v=V.astype(np.float32),E=E.astype(np.float32),ball=np.c_[B,np.full(2,R),np.full(2,RI)],up=np.array([e[0] for e in ED]),lo=np.array([e[1] for e in ED]),ML=ML,tone=0)
