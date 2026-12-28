"""The modeller's own paint is often darker or bluer than the design picture. Where nothing but that paint is seen (sides, folds) the main colour of the clothes is brought to the picture's. Run after htex.py."""
import numpy as np,os,shutil; from PIL import Image
if not os.path.exists("out/hfull_base_raw.png"): shutil.copy("out/hfull_base.png","out/hfull_base_raw.png")
H=np.load("out/hero.npz"); f=H["bf"]; b=np.array(Image.open("out/hfull_base_raw.png").convert("RGB")).astype(float)/255; d=np.array(Image.open("in/hfull_design.png").convert("RGB")).astype(float)/255; n=len(H["bv"]); smp=lambda t,uv: t[np.clip(((1-uv[:,1])*t.shape[0]).astype(int),0,t.shape[0]-1),np.clip((uv[:,0]*t.shape[1]).astype(int),0,t.shape[1]-1)]
c=np.zeros((n,3)); c[f.ravel()]=smp(b,H["buv"].reshape(-1,2)); q=smp(d,H["duvf"]); k=(H["bfront"]>.9)&(H["cloth"]>.35)&(H["outer"]>.5); L=lambda x: x@np.array([.3,.59,.11])
ref=np.median(c[k],0); near=k&(np.linalg.norm(c-ref,axis=1)<.16)&(np.linalg.norm(q-np.median(q[k],0),axis=1)<.20); lin=lambda x: np.clip(x,0,1)**2.2; g=np.median(lin(q[near]),0)/np.maximum(np.median(lin(c[near]),0),1e-4); ref=np.median(c[near],0); print("main colour",(ref*255).round(),"picture",(np.median(q[near],0)*255).round(),"gain",g.round(2))
g=np.clip(g,.4,4.5)
if np.abs(np.log(g)).max()>.10:
    ch=lambda x: x/np.maximum(x.sum(-1,keepdims=True),.03); w=np.clip(1.6-np.linalg.norm(ch(b)-ch(ref),axis=-1)/.055,0,1)*np.clip((L(b)-.03)/.06,0,1); o=(lin(b)*(1+(g-1)*w[...,None]))**(1/2.2); Image.fromarray((np.clip(o,0,1)*255).astype(np.uint8)).save("out/hfull_base.png"); print("toned",(w>.5).mean().round(3))
else: shutil.copy("out/hfull_base_raw.png","out/hfull_base.png")
