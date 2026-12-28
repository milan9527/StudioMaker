"""Take the eyes out of the design picture: irises completed under the lids, the white behind them, and the skin with its lash line drawn over the opening."""
import sys,numpy as np; from PIL import Image,ImageDraw,ImageFilter; import scipy.ndimage as nd, scipy.optimize as so
NAME=sys.argv[1]; R=4096; k=2; L=np.load(f"out/lm_{NAME}.npy")*k; im=np.array(Image.open(f"in/{NAME}_clean.png").convert("RGB")).astype(float); org=np.array(Image.open(f"in/{NAME}_design.png").convert("RGB").resize((R,R),Image.LANCZOS)).astype(float); M_=np.zeros((R,R))
for tail,head,out_,inn_,low in((46,55,33,133,145),(276,285,263,362,374)):          # brows and eyes stay as they were designed; only the skin round them was repainted
    x=sorted([L[tail,0],L[head,0]]); sg_=np.sign(L[head,0]-L[tail,0]); x0,x1=(x[0]+10,x[1]+34) if sg_>0 else (x[0]-34,x[1]-10); y0,y1=L[[tail,head,105 if tail==46 else 334],1].min()-34,L[low,1]+34; M_[int(y0):int(y1),int(x0):int(x1)]=1
OV=L[[10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109],:2]; cc=OV.mean(0); q_=cc+(OV-cc)*np.array([.76,.93]); z_=Image.new("L",(R,R)); ImageDraw.Draw(z_).polygon([tuple(x) for x in q_],fill=1); z_=np.array(z_)*1.; z_[:int(L[6,1])]=0; M_=np.maximum(M_,z_)          # nose, mouth and chin too
M_=nd.gaussian_filter(M_,18); ref=(M_>.5)&(org@[.3,.59,.11]>135)&(im@[.3,.59,.11]>135); gain=im[ref].mean(0)/org[ref].mean(0); print("gain",gain.round(3)); im=im*(1-M_[...,None])+org*gain*M_[...,None]; lum=im@[.3,.59,.11]
UP={-1:[33,246,161,160,159,158,157,173,133],1:[263,466,388,387,386,385,384,398,362]}; LO={-1:[155,154,153,145,144,163,7],1:[382,381,380,374,373,390,249]}
def poly(p,grow=0):
    m=Image.new("L",(R,R)); c=p.mean(0); q=c+(p-c)*(1+grow); ImageDraw.Draw(m).polygon([tuple(x) for x in q],fill=1); return np.array(m)>0
def dense(p): t=np.linspace(0,1,len(p)); from scipy.interpolate import PchipInterpolator as P_; s=np.linspace(0,1,60); return np.c_[P_(t,p[:,0])(s),P_(t,p[:,1])(s)]
out={}; skin=im.copy(); white=im.copy(); iris={}
for sg in(-1,1):
    p=np.r_[dense(L[UP[sg],:2]),dense(np.r_[L[[UP[sg][-1]],:2],L[LO[sg],:2],L[[UP[sg][0]],:2]])]; O=poly(p); inn=nd.binary_erosion(O,iterations=3); w=abs(L[UP[sg][0],0]-L[UP[sg][-1],0]); c0=L[468 if np.sign(L[468,0]-L[1,0])==sg else 473,:2]
    # the limbus: strongest step from dark to light along rays that stay inside the opening
    g=nd.gaussian_filter(lum,1.4); pts=[]; r0=w*.265
    for a in np.r_[np.linspace(-.35,1.05,70),np.linspace(np.pi-1.05,np.pi+.35,70)]:        # sideways and downwards, where white meets the iris
        d=np.array([np.cos(a),np.sin(a)]); r=np.arange(r0*.72,r0*1.35,.4); q=c0+r[:,None]*d; ok=nd.map_coordinates(inn*1.,[q[:,1],q[:,0]],order=1)>.9; v=nd.map_coordinates(g,[q[:,1],q[:,0]],order=1); s=np.gradient(nd.gaussian_filter1d(v,1.5)); s[~ok]=0; j=s.argmax()
        if s[j]>2.0 and ok[min(j+5,len(ok)-1)] and v[min(j+8,len(v)-1)]>105: pts.append(q[j])
    pts=np.array(pts); f=lambda x: np.hypot(pts[:,0]-x[0],pts[:,1]-x[1])-x[2]; s=so.least_squares(f,[*c0,w*.2],loss="soft_l1",f_scale=1.5).x; print("eye",sg,"points",len(pts),"centre",(s[:2]/k).round(1),"mp",(c0/k).round(1),"radius",(s[2]/k).round(2),"width",(w/k).round(1),"residual",np.abs(f(s)).mean().round(2)); out[sg]=(s,O,inn,w,p)
r=np.mean([out[s][0][2] for s in out]); yy,xx=np.mgrid[:R,:R]
for sg in(-1,1):
    s,O,inn,w,p=out[sg]; S=256; u=(np.arange(S)+.5)/S*2-1; X,Y=np.meshgrid(u*1.12,u*1.12); mx,my=s[0]+X*r,s[1]+Y*r; smp=np.stack([nd.map_coordinates(im[...,c],[my,mx],order=1) for c in range(3)],-1); vis=nd.map_coordinates(nd.binary_erosion(inn,iterations=3)*1.,[my,mx],order=1)>.95; lu=smp@[.3,.59,.11]; glint=nd.binary_dilation((lu>112)&(np.hypot(X,Y)<.85),iterations=9); vis&=~glint; iris[sg]=(smp,vis,np.hypot(X,Y),X)
# complete each from itself, its mirror image and the other eye, then from rings
I={}
for sg in(-1,1):
    A,v,rad,X=iris[sg]; B,vb,_,_=iris[-sg]; T=np.zeros_like(A); W=np.zeros(A.shape[:2])
    for a,m,wt in((A,v,1),(B[:,::-1],vb[:,::-1],1),(A[:,::-1],v[:,::-1],.6),(B,vb,.6)): sm=nd.gaussian_filter(m*1.,3)*m; T+=a*(sm*wt)[...,None]; W+=sm*wt
    T/=np.maximum(W,1e-6)[...,None]; ring=np.zeros((60,3)); b=np.clip((rad*50).astype(int),0,59)
    for q in range(60):
        j=(b==q)&(W>.2); ring[q]=T[j].mean(0) if j.sum()>6 else np.nan
    for c in range(3): z=np.isnan(ring[:,c]); ring[z,c]=np.interp(np.flatnonzero(z),np.flatnonzero(~z),ring[~z,c])
    f=np.clip(W/.5,0,1)[...,None]; f=nd.gaussian_filter(f,(4,4,0))*(W>.02)[...,None]; I[sg]=T*f+ring[b]*(1-f)
M=(I[-1]+I[1][:,::-1])/2                                             # one iris for both, mirrored, so that the eyes are a pair
rad=iris[1][2]; a=np.clip((1.03-rad)/.10,0,1); a=a*a*(3-2*a)
for sg,T in((-1,M),(1,M[:,::-1])): Image.fromarray(np.dstack([T.clip(0,255),a*255]).astype(np.uint8)).resize((512,512),Image.LANCZOS).save(f"in/iris_{'r' if sg<0 else 'l'}.png")
for sg in(-1,1):
    s,O,inn,w,p=out[sg]; box=(slice(int(p[:,1].min()-w*.6),int(p[:,1].max()+w*.6)),slice(int(p[:,0].min()-w*.6),int(p[:,0].max()+w*.6)))
    # skin: what lies just outside the opening is drawn over it
    m=nd.binary_dilation(O[box],iterations=12); i=nd.distance_transform_edt(m,return_distances=False,return_indices=True); t=im[box][i[0],i[1]]; t=np.where(m[...,None],nd.gaussian_filter(t,(1.5,1.5,0))*.82,im[box]); skin[box]=t
    # white: the iris is taken out and the shade of the lids runs on under them
    d=np.hypot(xx[box]-s[0],yy[box]-s[1]); good=nd.binary_erosion(O[box],iterations=4)&(d>r*1.10)&(lum[box]>112); ws=np.zeros(good.shape); acc=np.zeros((*good.shape,3))
    for sig,wt in((2,1),(7,.05),(22,.002),(70,.00002)): g_=nd.gaussian_filter(good*1.,sig); acc+=wt*np.stack([nd.gaussian_filter(im[box][...,c]*good,sig) for c in range(3)],-1); ws+=wt*g_
    t=acc/np.maximum(ws,1e-12)[...,None]; di=nd.distance_transform_edt(O[box]); do=nd.distance_transform_edt(~O[box]); up=np.interp(xx[box][0],np.sort(p[:60,0]),p[:60,1][np.argsort(p[:60,0])]); below=yy[box]-up[None]; sh=np.clip(below/(w*.16),0,1)*.26+.74; sh*=np.clip(1-do/(w*.8),.90,1); ex_=np.abs(xx[box]-(p[:,0].min()+p[:,0].max())/2)/(w/2); sh*=1-.30*np.clip((ex_-.62)/.38,0,1)**2; white[box]=t*sh[...,None]*np.array([1.0,.97,.96])
Image.fromarray(skin.clip(0,255).astype(np.uint8)).save(f"in/{NAME}_skin.png"); Image.fromarray(white.clip(0,255).astype(np.uint8)).save(f"in/{NAME}_white.png")
np.savez(f"out/eyes_{NAME}.npz",r=r/k,cl=out[1][0][:2]/k,cr=out[-1][0][:2]/k)
b=np.load("out/facebox.npy")*k; bb=(int(b[0]+.2*(b[2]-b[0])),int(b[1]+.32*(b[3]-b[1])),int(b[0]+.8*(b[2]-b[0])),int(b[1]+.5*(b[3]-b[1]))); Z=Image.new("RGB",(1200,1300)); [Z.paste(Image.fromarray(x.clip(0,255).astype(np.uint8)).crop(bb).resize((1200,360)),(0,360*j)) for j,x in enumerate((im,skin,white))]
bg=Image.new("RGB",(200,200),(200,190,190)); [Z.paste(Image.alpha_composite(bg.convert("RGBA"),Image.open(f"in/iris_{c}.png").resize((200,200))).convert("RGB"),(300+300*j,1090)) for j,c in enumerate("rl")]; Z.save("eyes.jpg",quality=93)
