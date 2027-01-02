"""pick.py : the cast from a side, with a grid of pixels; pick(view, x,y) -> point"""
import sys; sys.path.insert(0,"/home/ec2-user/lab"); from ras import raster; import numpy as np
from PIL import Image,ImageDraw
import os; HAND=os.environ.get("HAND","b"); z=np.load(f"linc/{HAND}.npz"); V,F=z["V"].astype(float),z["F"]
if HAND=="a": V=V*[-1,1,1]; F=F[:,::-1]; import trimesh; N=np.asarray(trimesh.Trimesh(V,F,process=False).vertex_normals)
VW=dict(back=((0,0,-1),(0,1,0)),thumb=((1,0,-.15),(0,1,0)),pink=((-1,0,-.15),(0,1,0)),low=((0,-.8,-.6),(0,.6,-.8)),palm=((0,0,1),(0,1,0)),under=((0,-1,.05),(0,0,-1)),pl=((0,-.55,.8),(0,.8,.55)),bt=((.6,0,-.8),(0,1,0)))
def ren(n,px=1000):
    d,up=[np.array(a,float) for a in VW[n]]; d/=np.linalg.norm(d); x=np.cross(up,d); x/=np.linalg.norm(x); y=np.cross(d,x); q=np.stack([V@x,V@y,-(V@d)],1); lo,hi=q[:,:2].min(0),q[:,:2].max(0); k=px*.95/max(hi-lo); P=np.c_[(q[:,0]-(lo+hi)[0]/2)*k+px/2,px/2-(q[:,1]-(lo+hi)[1]/2)*k,q[:,2]]; D,T,B=raster(P,F.astype(np.int64),px,px); m=T>=0; X=np.full((px,px,3),np.nan); X[m]=(V[F[T[m]]]*B[m][...,None]).sum(1); n_=(N[F[T[m]]]*B[m][...,None]).sum(1); im=np.full((px,px),.15); l=.65*x+.6*y+.35*d; l/=np.linalg.norm(l); im[m]=.1+.9*np.clip(n_@l,0,1); return X,(im**.7*255).astype(np.uint8)
if __name__=="__main__":
    for n in sys.argv[1:]:
        X,im=ren(n); a=Image.fromarray(im).convert("RGB"); d=ImageDraw.Draw(a); [(d.line((i,0,i,999),fill=(90,90,40)),d.line((0,i,999,i),fill=(90,90,40)),d.text((i+2,2),str(i),fill=(255,255,0)),d.text((2,i+2),str(i),fill=(255,255,0))) for i in range(0,1000,100)]; a.save(f"/tmp/cg/z/pk{HAND}_{n}.jpg",quality=82)
