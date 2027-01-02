"""disp.py : what the cast has more than the mean hand, in mm along the skin, for every point of the fine hand of zh/hand4.py -> linc/disp.npz"""
import sys,numpy as np,trimesh,time; sys.path[:0]=["/home/ec2-user/lab","/home/ec2-user/lab/real"]; from scipy.spatial import cKDTree; from scipy.sparse import coo_matrix; T0=time.time()
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); un=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12); sub=lambda a,F:trimesh.remesh.subdivide_loop(a.astype(float),F,iterations=3)
P=np.load("/home/ec2-user/lab/mhr/poses.npz"); q=np.load("linc/fit.npz"); u=P["u"]; F=P["f"]; V,F1=sub(q["v"][u],F); W,_=sub(np.c_[P["fing"][:,0],P["fing"][:,1:].sum(1),P["hand"]],F); n=len(V)
def nrm(V,F): e=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); return un(np.stack([np.bincount(F.ravel(),np.repeat(e[:,c],3),len(V)) for c in range(3)],1))
z=np.load("linc/b.npz"); m=trimesh.Trimesh(z["V"]/1000,z["F"],process=False); SV,SF=trimesh.remesh.subdivide(m.vertices,m.faces); SV,SF=trimesh.remesh.subdivide(SV,SF); SN=nrm(SV,SF); N=nrm(V,F1); N*=np.sign((N*(V-V.mean(0))).sum()); SN*=np.sign((SN*(SV-SV.mean(0))).sum()); kd=cKDTree(SV); print("cast points",len(SV),round(time.time()-T0))
use=np.flatnonzero(W[:,2]>.05); d=np.zeros(n); mk=np.zeros(n); x=np.zeros(len(use))
for it in range(5):
    Y=V[use]+N[use]*x[:,None]; dd,i=kd.query(Y,k=6,workers=7); w=1/(dd+1e-4)**2; w/=w.sum(1,keepdims=True); p=(SV[i]*w[...,None]).sum(1); ns=un((SN[i]*w[...,None]).sum(1)); dn=(ns*N[use]).sum(1); x=np.clip(x+((p-Y)*ns).sum(1)/np.maximum(dn,.35),-.008,.008)
lat=dd[:,0]; ok=S_((dn-.45)/.3)*S_((.0012-lat)/.0008)*S_((.0062-np.abs(x))/.002); d[use]=x*1000; mk[use]=ok; np.savez("linc/disp.npz",d=d,m=mk,n=N,v=V,w=W); print("used",(ok>.5).mean().round(2),"mm",np.percentile(x[ok>.5]*1000,[1,10,50,90,99]).round(2),round(time.time()-T0))
# seen on the fitted hand: the mean hand, the cast, what is moved
from shade import view; from PIL import Image
Fh=F1[(W[:,2]>.05)[F1].all(1)]; us=np.unique(Fh); mp=np.full(n,-1); mp[us]=np.arange(len(us)); Fh=mp[Fh]; X1=V[us]; X2=(V+N*(d*mk/1000)[:,None])[us]; o=[]
for dr,up in(((0,0,-1),(0,1,0)),((.8,0,-.5),(0,1,0))): o.append(np.concatenate([view(a,f,nrm(a,f)*sg,dr,up,500) for a,f,sg in((X1,Fh,1),(X2,Fh,1),(z["V"]/1000.,z["F"],1))],1))
Image.fromarray(np.concatenate(o,0)).resize((1000,667)).save("/tmp/cg/z/dsp.jpg",quality=88)
