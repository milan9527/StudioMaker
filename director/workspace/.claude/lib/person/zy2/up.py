import os,sys; O="out/up"; os.makedirs(O,exist_ok=True); import torch,numpy as np; from diffusers import ZImageImg2ImgPipeline; from PIL import Image; import torchvision
# up.py picture x0 y0 x1 y1 scale strength tag : tiles of a face drawn again finer, blended
f,x0,y0,x1,y1,sc,sts,tag0=sys.argv[1:9]; x0,y0,x1,y1=map(int,(x0,y0,x1,y1)); sc=float(sc)          # sts: strengths 0.22,0.36
p=ZImageImg2ImgPipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo",torch_dtype=torch.bfloat16).to("cuda"); p.set_progress_bar_config(disable=True)
im=Image.open(f).convert("RGB").crop((x0,y0,x1,y1)); W,H=[int(round(a*sc/16))*16 for a in im.size]; im=im.resize((W,H),Image.LANCZOS); T,OV=1280,256; A=np.asarray(im,np.float32); out=np.zeros_like(A); wt=np.zeros((H,W,1),np.float32)
xs=sorted({min(a,max(W-T,0)) for a in range(0,max(W-OV,1),T-OV)}); ys=sorted({min(a,max(H-T,0)) for a in range(0,max(H-OV,1),T-OV)}); ra=np.clip(np.minimum(np.arange(T)+1,T-np.arange(T))/OV,0.01,1); w=(ra[:,None]*ra[None])[...,None].astype(np.float32); print(W,H,len(xs)*len(ys),"tiles",flush=True)
PR="微距皮肤摄影，一位三十三岁东方男子脸部特写，超写实，极其清晰，真实皮肤：毛孔、细小皮沟纹理、细绒毛、唇纹、一根根眉毛，平光无阴影，没有磨皮，没有化妆，哑光。"
for st in map(float,sts.split(',')):
    tag=tag0+str(int(st*100)); out[:]=0; wt[:]=0
    for y in ys:
        for x in xs:
            t=Image.fromarray(A[y:y+T,x:x+T].astype(np.uint8)); r=p(prompt=PR,image=t,strength=st,width=T,height=T,num_inference_steps=12,guidance_scale=0.0,generator=torch.Generator("cuda").manual_seed(7)).images[0]; r=np.asarray(r,np.float32); src=np.asarray(t,np.float32)
            from scipy.ndimage import gaussian_filter as g; r=r+(g(src,(24,24,0))-g(r,(24,24,0))); out[y:y+T,x:x+T]+=r*w; wt[y:y+T,x:x+T]+=w
    Image.fromarray(np.clip(out/wt,0,255).astype(np.uint8)).save(f"{O}/{tag}.png"); print("ok")
