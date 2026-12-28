# The modeller painted her coat much darker than the picture wherever the picture does not show it (inside of the lapels, sides, back): the coat's blue-green is brought to the picture's.
import numpy as np, os
from PIL import Image
o="real/people/suniang/"; H=np.load(o+"out/hero.npz"); org=o+"out/hfull_base_precollar.png"; f=H["bf"]; n=len(H["bv"])
s=lambda t,u: t[np.clip(((1-u[:,1])*t.shape[0]).astype(int),0,t.shape[0]-1),np.clip((u[:,0]*t.shape[1]).astype(int),0,t.shape[1]-1)]
B=np.array(Image.open(org).convert("RGB")).astype(float)/255; D=np.array(Image.open(o+"in/hfull_design.png").convert("RGB")).astype(float)/255; cb=np.zeros((n,3)); cb[f.ravel()]=s(B,H["buv"].reshape(-1,2)); cd=s(D,H["duvf"])
teal=lambda c:(c[...,2]>c[...,0]+.07)&(c[...,1]>c[...,0]+.04); k=(H["bfront"]>.9)&teal(cb)&teal(cd); lin=lambda x:np.clip(x,0,1)**2.2; a,b=np.median(cb[k],0),np.median(cd[k],0); g=lin(b)/lin(a); print("coat",(a*255).round(),"picture",(b*255).round(),"gain",g.round(2),k.sum())
g=np.clip(g*.85,.5,9); d=(B[...,2]-B[...,0]-.06)/.05; w=np.clip(d,0,1)*np.clip((B[...,1]-B[...,0]-.03)/.04,0,1)*np.clip((.42-B@[.3,.59,.11])/.1,0,1); O=(lin(B)*(1+(g-1)*w[...,None]))**(1/2.2); Image.fromarray((np.clip(O,0,1)*255).astype(np.uint8)).save(o+"out/hfull_base.png"); print("toned",(w>.5).mean().round(3))
