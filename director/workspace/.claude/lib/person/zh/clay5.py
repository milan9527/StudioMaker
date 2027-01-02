import sys; sys.path[:0]=["/home/ec2-user/lab/real"]; from shade import view; import numpy as np; from PIL import Image
un=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
def nrm(V,F): e=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); return un(np.stack([np.bincount(F.ravel(),np.repeat(e[:,c],3),len(V)) for c in range(3)],1))
o=[]
for f in sys.argv[1:]:
    Z=np.load(f); V=Z["L_v"].astype(float); k=Z["L_k"]; F=Z["f"][k[Z["f"]].all(1)]; us=np.unique(F); mp=np.full(len(V),-1); mp[us]=np.arange(len(us)); F=mp[F]; V=V[us]; N=nrm(V,F); N*=np.sign((N*(V-V.mean(0))).sum()); o.append(np.concatenate([view(V,F,N,d,(0,0,1),500) for d in((1,-.35,.0),(.25,-1,0),(1,.6,0),(-1,-.2,0))],1))
Image.fromarray(np.concatenate(o,0)).resize((1000,250*len(o)) if len(o)>1 else (2000,500),Image.LANCZOS).save("/tmp/cg/z/cl5.jpg",quality=90)
