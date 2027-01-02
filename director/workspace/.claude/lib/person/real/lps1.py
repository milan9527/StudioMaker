import sys,numpy as np,trimesh; sys.path[:0]=["/home/ec2-user/lab"]; from ras import raster; from PIL import Image; import time; T0=time.time(); Image.MAX_IMAGE_PIXELS=None
v,t,f,ft=[],[],[],[]
for l in open("lps/x/head.OBJ"):
    p=l.split()
    if not p: continue
    if p[0]=="v": v.append([float(x) for x in p[1:4]])
    elif p[0]=="vt": t.append([float(x) for x in p[1:3]])
    elif p[0]=="f": q=[x.split("/") for x in p[1:]]; [(f.append([int(q[a][0])-1 for a in(0,i,i+1)]),ft.append([int(q[a][1])-1 for a in(0,i,i+1)])) for i in range(1,len(q)-1)]
V,T,F,FT=map(np.array,(v,t,f,ft)); print(V.shape,T.shape,F.shape,V.min(0),V.max(0),T.min(0),T.max(0)); np.savez("lps/h.npz",V=V,T=T,F=F,FT=FT)
B=np.asarray(Image.open("lps/x/bump.png")); print(B.shape,B.dtype,np.percentile(B,[0,1,50,99,100])); C=np.asarray(Image.open("lps/x/lambertian.jpg").convert("RGB"))
S=1100; ex=np.ptp(V,0); k=S*.95/max(ex[0],ex[1]); c=(V.max(0)+V.min(0))/2; P=np.c_[(V[:,0]-c[0])*k+S/2,S/2-(V[:,1]-c[1])*k,-V[:,2]]; D,J,W=raster(P,F.astype(np.int64),S,S); m=J>=0; uv=(T[FT[J[m]]]*W[m][...,None]).sum(1); im=np.full((S,S,3),40,np.uint8); im[m]=C[np.clip(((1-uv[:,1])*4096).astype(int),0,4095),np.clip((uv[:,0]*4096).astype(int),0,4095)]; Image.fromarray(im).save("lps/front.png"); Image.fromarray(im).resize((800,800)).save("/tmp/cg/z/lp1.jpg")
from lm import detect; L=detect(Image.fromarray(im)); print("marks",None if L is None else L.shape, round(time.time()-T0)); np.savez("lps/lm.npz",L=L,k=k,c=c,S=S)
mm=np.linalg.norm(V[F[:,0]]-V[F[:,1]],axis=1)/np.maximum(np.linalg.norm(T[FT[:,0]]-T[FT[:,1]],axis=1)*6000,1e-9); print("units a texel",np.median(mm)); a=B[2600:3100,2700:3200].astype(float); a=(a-a.min())/np.ptp(a); Image.fromarray((a*255).astype(np.uint8)).save("/tmp/cg/z/lp2.jpg")
