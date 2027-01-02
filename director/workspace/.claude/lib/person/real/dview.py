import sys,numpy as np; sys.path.insert(0,"."); from shade import view; from PIL import Image; import trimesh
q=np.load("linc/disp.npz"); V,N,d,mk,W=q["v"],q["n"],q["d"],q["m"],q["w"]; P=np.load("/home/ec2-user/lab/mhr/poses.npz"); z=np.load("linc/b.npz"); F1=trimesh.remesh.subdivide_loop(P["flat"].astype(float),P["f"],iterations=3)[1]; un=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
def nrm(V,F): e=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); return un(np.stack([np.bincount(F.ravel(),np.repeat(e[:,c],3),len(V)) for c in range(3)],1))
n=len(V); Fh=F1[(W[:,2]>.05)[F1].all(1)]; us=np.unique(Fh); mp=np.full(n,-1); mp[us]=np.arange(len(us)); Fh=mp[Fh]; X1=V[us]; X2=(V+N*(d*mk/1000)[:,None])[us]; o=[]; s0=np.sign((nrm(X1,Fh)*N[us]).sum())
for dr,up in(((0,0,-1),(0,1,0)),((.8,0,-.5),(0,1,0))): o.append(np.concatenate([view(a,f,nrm(a,f)*sg,dr,up,500) for a,f,sg in((X1,Fh,s0),(X2,Fh,s0),(z["V"]/1000.,z["F"],1))],1))
Image.fromarray(np.concatenate(o,0)).resize((1000,667)).save("/tmp/cg/z/dsp.jpg",quality=88)
