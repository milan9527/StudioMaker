"""joinf.py : fine tiles joined; low tones from the picture, fine ones from the tiles -> d/front3.png (3x), d/fine_hp.npy"""
import json,numpy as np; from PIL import Image; from scipy.ndimage import gaussian_filter as g; K=1280/420
for f,n,L in json.load(open("fine.json")):
    im=Image.open("d/k2/"+f).convert("RGB"); W,H=[round(a*K) for a in im.size]; A=np.asarray(im.resize((W,H),3),np.float32); D=np.zeros((H,W,3),np.float32); w=np.zeros((H,W,1),np.float32); r=np.clip(np.minimum(np.arange(1280)+1,1280-np.arange(1280))/200.,.01,1)**1.5; k_=(r[:,None]*r[None])[...,None].astype(np.float32)
    for k,(x,y,s) in enumerate(L):
        x0,y0=round(x*K),round(y*K); t=np.asarray(Image.open(f"d/fine/{n}_{k}.png").convert("RGB"),np.float32); h,b=min(1280,H-y0),min(1280,W-x0); a=A[y0:y0+h,x0:x0+b]; t=t[:h,:b]
        # a shift of the tile against the picture is taken out
        ga,gt=[(lambda z:z-g(z,12))(g(q.mean(2),3)) for q in(a,t)]; c=np.fft.irfft2(np.fft.rfft2(ga)*np.conj(np.fft.rfft2(gt)),ga.shape); i=np.unravel_index(c.argmax(),c.shape); dy,dx=[int(v-s_ if v>s_/2 else v) for v,s_ in zip(i,c.shape)]; (abs(dy)<12 and abs(dx)<12) or (dy:=0,dx:=0); t=np.roll(t,(dy,dx),(0,1)); print(k,"shift",dy,dx,end="; ")
        S=16; hp=(t-g(t,(S,S,0)))*(.45 if k<3 else .8); D[y0:y0+h,x0:x0+b]+=hp*k_[:h,:b]; w[y0:y0+h,x0:x0+b]+=k_[:h,:b]
    D/=np.maximum(w,1e-3); base=np.stack([g(A[...,c],16) for c in range(3)],-1); m=np.clip(w/.05,0,1); out=base+D*m+(A-base)*(1-m); Image.fromarray(np.clip(out,0,255).astype(np.uint8)).save("d/front3.png"); print("\n",out.shape)
