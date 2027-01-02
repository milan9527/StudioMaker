import sys; sys.path.insert(0,"/home/ec2-user/lab"); from ras import raster; import numpy as np,trimesh; from PIL import Image
def view(V,F,N,d,up,px=480):
    d=np.array(d,float); d/=np.linalg.norm(d); x=np.cross(up,d); x/=np.linalg.norm(x); y=np.cross(d,x); q=np.stack([V@x,V@y,-(V@d)],1); lo,hi=q[:,:2].min(0),q[:,:2].max(0); k=px*.94/max(hi-lo); P=np.c_[(q[:,0]-(lo+hi)[0]/2)*k+px/2,px/2-(q[:,1]-(lo+hi)[1]/2)*k,q[:,2]]; D,T,B=raster(P,F.astype(np.int64),px,px); m=T>=0; n=(N[F[T[m]]]*B[m][...,None]).sum(1); n/=np.linalg.norm(n,axis=1,keepdims=True); l=.7*x+.5*y+.45*d; l/=np.linalg.norm(l); im=np.full((px,px,3),.15); im[m]=(.12+.85*np.clip(n@l,0,1))[:,None]; return (im**.6*255).astype(np.uint8)
if __name__=="__main__":
    s=trimesh.load(sys.argv[1],process=False); gs=list(s.geometry.values()) if hasattr(s,"geometry") else [s]; out=[]
    for i,g in enumerate(gs): print(i,len(g.vertices),len(g.faces),g.extents,getattr(g.visual,"material",None)); [out.append(view(np.asarray(g.vertices),np.asarray(g.faces),np.asarray(g.vertex_normals),d,(0,1,.01))) for d in((0,0,1),(1,0,0),(0,0,-1),(-1,0,0))[:4 if len(gs)<3 else 2]]
    Image.fromarray(np.concatenate([np.concatenate(out[i:i+4],1) for i in range(0,len(out),4)],0)).resize((1000,250*(len(out)//4))).save(sys.argv[2],quality=90)
