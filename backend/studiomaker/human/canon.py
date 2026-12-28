"""Heads of one size: when the portrait was framed closer or wider than usual, model and pictures are brought to the size all later measures are made for. canon.py NAME model.glb"""
import sys,os,math,json,numpy as np,trimesh; from PIL import Image
Image.MAX_IMAGE_PIXELS=None; NAME,GLB=sys.argv[1:3]; R=2048; DIST=.5/math.tan(.1); done=f"out/canon_{NAME}.json"
if os.path.exists(done): print("already"); sys.exit()
L=np.load(f"out/lm_{NAME}.npy"); eye=L[[33,133,362,263],1].mean(); chin=L[152,1]; h=(chin-eye)/R; s=.137/h
if abs(s-1)<.15: json.dump({"scale":1},open(done,"w")); print("usual size",round(1/s,2)); sys.exit()
y0=-.166/s; k=s*(DIST/(DIST+y0))/(DIST/(DIST+s*y0))          # the picture keeps lying on the face although the eye point stays where it is
t=trimesh.load(GLB,process=False); [setattr(g,"vertices",np.asarray(g.vertices)*s) for g in(t.geometry.values() if hasattr(t,"geometry") else [t])]; t.export(GLB)
for n in(f"in/{NAME}_design.png",f"in/{NAME}_clean.png"):
    a=np.array(Image.open(n).convert("RGB")); z=len(a); p=max(0,int(z*(1/k-1)/2)+8); a=np.pad(a,((p,p),(p,p),(0,0)),mode="edge"); w=z/k; c=len(a)/2; Image.fromarray(a).resize((z,z),Image.LANCZOS,box=(c-w/2,c-w/2,c+w/2,c+w/2)).save(n)
L[:,:2]=(L[:,:2]-R/2)*k+R/2; 
if L.shape[1]>2: L[:,2]*=k
np.save(f"out/lm_{NAME}.npy",L); b=np.array(np.load("out/facebox.npy"),float); np.save("out/facebox.npy",(b-R/2)*k+R/2); json.dump({"scale":s,"picture":k},open(done,"w")); print("face was",round(1/s,2),"times the usual size; scaled",round(s,3),round(k,3))
