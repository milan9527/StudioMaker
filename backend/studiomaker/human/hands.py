"""Finger bones for a modelled hand: joints seen by MediaPipe on a plain picture of the palm, put in the middle of the flesh, and weights along the fingers. hands_hero.npz"""
import numpy as np,mediapipe as mp; from PIL import Image; from ras import raster; from hv import frame,v,w,n,f,J; from scipy.spatial import cKDTree; from scipy.sparse import coo_matrix,diags
from mediapipe.tasks.python import vision,BaseOptions
det=vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(base_options=BaseOptions(model_asset_path=__import__("os").environ["HUMAN_TASKS"]+"/hand_landmarker.task",delegate=BaseOptions.Delegate.CPU),num_hands=1,min_hand_detection_confidence=.15,min_hand_presence_confidence=.1)); out={}; pics=[]
SC,SZ=3600,900
for q in "lr":
    o,L,N,S=frame(q); used=(w[:,n.index("hand_"+q)]+w[:,n.index("fore_"+q)]>.5); F=f[used[f].all(1)]; best=None
    for sg in(1,-1):
        for up in(1,-1):
            d=v-o; X=SZ/2+d@S*sg*up*SC; Y=(SZ/2+(d@L-.08)*up*SC); dep={}
            for side in(1,-1): D,I,B=raster(np.c_[X,Y,-(d@N)*sg*side],F,SZ,SZ); dep[side]=np.where(I>=0,D*side,np.nan); 
            D,I,B=raster(np.c_[X,Y,-(d@N)*sg],F,SZ,SZ); im=np.full((SZ,SZ,3),205.); h=I>=0; a=v[F[I[h]]]; nn=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]); nn/=np.linalg.norm(nn,axis=1,keepdims=True)+1e-12; im[h]=np.array([232,184,160.])*(.45+.55*np.abs(nn@(N*.85+S*.3+L*.4)))[:,None]; im=np.clip(im,0,255).astype(np.uint8); r=det.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(im)))
            if not r.hand_landmarks: continue
            sc=r.handedness[0][0].score; p=np.array([[k.x*SZ,k.y*SZ] for k in r.hand_landmarks[0]]); inside=np.mean([h[int(np.clip(y,0,SZ-1)),int(np.clip(x,0,SZ-1))] for x,y in p]); print(q,sg,up,"score",round(sc,2),"inside",inside.round(2))
            gap=[]
            for i in(8,12,16,20):          # past the tip of a finger there is nothing any more
                u_=(p[i]-p[i-1])/np.linalg.norm(p[i]-p[i-1]); k_=0
                while k_<160 and h[int(np.clip(p[i][1]+u_[1]*k_,0,SZ-1)),int(np.clip(p[i][0]+u_[0]*k_,0,SZ-1))]: k_+=4
                gap.append(k_)
            good=inside+sc*.2-max(gap)/120.+(.1 if sg==1 else 0); print("   tip gaps",gap)
            if best is None or good>best[0]: best=(good,p,sg,up,dep,im)
    if best is None: raise SystemExit(f"no hand found in the picture of hand {q}")
    _,p,sg,up,dep,im=best; P=[]; whole=(dep[1]+dep[-1])/2; r0=3; p=np.clip(p,r0,SZ-1-r0); yy,xx=np.nonzero(np.isfinite(whole[r0:SZ-r0,r0:SZ-r0])); yy,xx=yy+r0,xx+r0
    for k,(x,y) in enumerate(p):          # a joint seen just beside the hand has no depth: it moves to the nearest place that has
        if not np.isfinite(whole[int(y),int(x)]): m=((xx-x)**2+(yy-y)**2).argmin(); print(q,"joint",k,"moved",round(float(np.hypot(xx[m]-x,yy[m]-y))),"pixels into the hand"); p[k]=xx[m],yy[m]
    for x,y in p:
        yy,xx=np.mgrid[0:SZ,0:SZ] if False else (None,None); xi,yi=int(x),int(y); mid=(dep[1][yi-r0:yi+r0+1,xi-r0:xi+r0+1]+dep[-1][yi-r0:yi+r0+1,xi-r0:xi+r0+1])/2; m=np.nanmedian(mid) if np.isfinite(mid).any() else np.nan; P.append(o+S*((x-SZ/2)/SC*sg*up)+L*((y-SZ/2)/SC*up+.08)+N*(-m*sg))
    P=np.array(P); assert np.isfinite(P).all(),"joints without depth"
    from PIL import ImageDraw; I_=Image.fromarray(im); dr=ImageDraw.Draw(I_)
    for ch in((0,1,2,3,4),(0,5,6,7,8),(0,9,10,11,12),(0,13,14,15,16),(0,17,18,19,20)): dr.line([tuple(p[i]) for i in ch],fill=(20,60,220),width=4); [dr.ellipse([p[i][0]-6,p[i][1]-6,p[i][0]+6,p[i][1]+6],fill=(220,30,30)) for i in ch]
    pics.append(I_); out[q+"_joints"]=P; out[q+"_L"],out[q+"_N"],out[q+"_S"],out[q+"_o"]=L,N,S,o
CH=((1,2,3,4),(5,6,7,8),(9,10,11,12),(13,14,15,16),(17,18,19,20)); E=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),1),axis=0); W=coo_matrix((np.ones(2*len(E)),(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),shape=(len(v),)*2).tocsr(); W=diags(1/np.maximum(np.asarray(W.sum(1)).ravel(),1))@W
def seg(p,a,b): d=b-a; t=np.clip((p-a)@d/(d@d),0,1); return np.linalg.norm(p-a-t[:,None]*d,axis=1)
for q in "lr":
    P=out[q+"_joints"]; L,N,S,o=[out[q+k] for k in("_L","_N","_S","_o")]; tip={4:3,8:7,12:11,16:15,20:19}
    for a_,b_ in tip.items(): P[a_]=P[a_]+(P[a_]-P[b_])*.25
    ids=np.flatnonzero(w[:,n.index("hand_"+q)]>.02); p=v[ids]; D=np.full((len(ids),16),9.); palm=[(0,5),(0,9),(0,13),(0,17),(5,9),(9,13),(13,17),(0,1),(1,5)]
    D[:,0]=np.min([seg(p,P[a],P[b]) for a,b in palm],0)-.004
    for i,c in enumerate(CH):
        for j in range(3): D[:,1+i*3+j]=seg(p,P[c[j]],P[c[j+1]])
    # a finger begins at its knuckle: behind it everything belongs to the palm
    for i,c in enumerate(CH):
        u=(P[c[1]]-P[c[0]]); u/=np.linalg.norm(u); back=(p-P[c[0]])@u<(-.004 if i else .0); D[back,1+i*3:4+i*3]+=.05
    own=D.argmin(1); X=np.zeros((len(v),16)); X[ids,own]=1; mask=np.zeros(len(v)); mask[ids]=1; Y=X.copy()
    for _ in range(5): Y=np.where(mask[:,None]>0,.45*Y+.55*(W@Y),X)
    Y=Y[ids]; Y/=np.maximum(Y.sum(1,keepdims=True),1e-9); out[q+"_ids"]=ids.astype(np.int32); out[q+"_w"]=Y.astype(np.float32); print(q,"verts",len(ids),"per bone",np.bincount(own,minlength=16)); out[q+"_joints"]=P
# what is skin, not glove; its colour, a little redder at joints and tips; nails
from PIL import Image as Im_; Hz=np.load("out/hero.npz"); tx=np.array(Im_.open("out/hfull_base.png").convert("RGB"))/255.; uv=Hz["buv"].reshape(-1,2); col=np.zeros((len(v),3)); col[f.ravel()]=tx[np.clip(((1-uv[:,1])*tx.shape[0]).astype(int),0,tx.shape[0]-1),np.clip((uv[:,0]*tx.shape[1]).astype(int),0,tx.shape[1]-1)]; lm=col@[.3,.59,.11]
from scipy.sparse.csgraph import connected_components
tone=np.zeros((len(v),3)); nail=np.zeros(len(v)); skinh=np.zeros(len(v))
for q in "lr":
    ids=out[q+"_ids"]; Y=out[q+"_w"]; P=out[q+"_joints"]; N=out[q+"_N"]; p=v[ids]; sk=((lm[ids]>.24)|(Y[:,1:].sum(1)>.5)).astype(float); x=np.zeros(len(v)); x[ids]=sk
    on_=np.zeros(len(v),bool); on_[ids]=sk>.5; e_=E[on_[E].all(1)]; _,l_=connected_components(coo_matrix((np.ones(len(e_)),(e_[:,0],e_[:,1])),shape=(len(v),)*2),directed=False); keep_=np.bincount(l_[ids[Y[:,1:].sum(1)>.6]]).argmax(); x[l_!=keep_]=0          # skin is one piece; a gleam on the glove is not
    for _ in range(4): x=np.where(np.isin(np.arange(len(v)),ids),.4*x+.6*(W@x),0)
    skinh=np.maximum(skinh,x); red=np.zeros(len(ids))
    for i,c in enumerate(CH):
        for j in(0,1,2): red=np.maximum(red,np.exp(-(np.linalg.norm(p-P[c[j]],axis=1)/.0085)**2)*.6*(((p-P[c[j]])@N)<.002))
        t=P[c[3]]; b=P[c[2]]; d=(t-b)/np.linalg.norm(t-b); u=(p-b)@d/np.linalg.norm(t-b); red=np.maximum(red,np.clip((u-.35)/.5,0,1)*(Y[:,3+i*3]>.4)*.55); r=p-b-((p-b)@d)[:,None]*d; back=-N if i else -(N*.45+out[q+"_S"]*.80)/np.linalg.norm(N*.45+out[q+"_S"]*.80); e=r@back/np.maximum(np.linalg.norm(r,axis=1),1e-6); nail[ids]=np.maximum(nail[ids],np.clip((e-.62)/.2,0,1)*np.clip((u-.38)/.12,0,1)*(Y[:,3+i*3]>.5))
    red=np.maximum(red,np.clip(((p-P[9])@N)/.012,0,1)*.35); base=np.array([.895,.722,.660]); tone[ids]=base*(1-red[:,None]*np.array([.03,.17,.18]))
out["dark"]=(lm<.22).astype(np.float32); out["tone"]=tone.astype(np.float32); out["nail"]=nail.astype(np.float32); out["skin"]=skinh.astype(np.float32); print("skin of the hands",(skinh>.5).sum(),"nail",(nail>.5).sum())
np.savez("out/hands_hero.npz",**out); a=Image.new("RGB",(1800,900)); a.paste(pics[0],(0,0)); a.paste(pics[1],(900,0)); a.save("z.jpg")
