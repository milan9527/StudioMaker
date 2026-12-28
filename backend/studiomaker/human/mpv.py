"""Quick look at the performance on the bare body: python mpv.py angle t1,t2,.. [zoom centre z]"""
import sys,numpy as np,fingers; from PIL import Image,ImageDraw; from ras import raster
H=np.load("out/hero.npz"); U=__import__("who").UF; v=H["bv"].astype(float)*U; w=H["bw"].astype(float); f=H["bf"].astype(np.int64); J={str(k):x*U for k,x in zip(H["jnames"],H["joints"])}; HA=dict(np.load("out/hands_hero.npz")); TAKE=__import__("os").environ.get("TAKE",""); Q=np.load(TAKE+"mo.npz"); names=[str(x) for x in Q["names"]]; nm=[str(x) for x in H["names"]]
rest={"pelvis":J["pelvis"],"torso":J["pelvis"],"head":J["neck"],**{a+"_"+s:J[b+"_"+s] for s in "lr" for a,b in(("arm","sh"),("fore","el"),("hand","wr"),("leg","hip"),("shin","kn"),("foot","an"))}}
import os,cloth; SK=None
if os.path.exists(TAKE+'skirt.npz'): _,_,_,SK=cloth.load(); w[SK.ids]=SK.w; SD_=np.load(TAKE+'skirt.npz')['d']
face=np.random.default_rng(0); f=f[::1]
TK_=np.load(TAKE+'tuck.npz') if os.path.exists(TAKE+'tuck.npz') else None
def at(i,tucked=True):
    x=v.copy()
    for h,s in enumerate("lr"): k,y=fingers.bend(v,s,HA,Q["fingers"][i,h]); x[k]=y
    o=np.zeros_like(v)
    for j,n in enumerate(nm): m=w[:,j]>1e-3; r=names.index(n); o[m]+=((x[m]-rest[n])@Q["R"][i,r].T+Q["X"][i,r])*w[m,j:j+1]
    if SK is not None: o[SK.ids]=SK.add(o[SK.ids],SD_[i].astype(float))
    if tucked and TK_ is not None: o[TK_['ids']]+=TK_['d'][i].astype(float)
    return o
if __name__=="__main__":
    A=np.radians(float(sys.argv[1])); T=[float(x) for x in sys.argv[2].split(",")]; Z=float(sys.argv[3]) if len(sys.argv)>3 else 1.; cz=float(sys.argv[4]) if len(sys.argv)>4 else .82; W,HH=(250,500); cols=8; rows=(len(T)+cols-1)//cols; im=Image.new("RGB",(W*cols,HH*rows),(90,90,90))
    for c,t in enumerate(T):
        i=int(t*24); x=at(i); p=Q["X"][i,0]; d=x-np.array([p[0],p[1],0]); X=d[:,0]*np.cos(A)+d[:,1]*np.sin(A); Y=-d[:,0]*np.sin(A)+d[:,1]*np.cos(A); D,I,B=raster(np.c_[W/2+X*270*Z,HH/2-(d[:,2]-cz)*270*Z,Y],f,W,HH); h=I>=0; a=x[f[I[h]]]; n=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12; g=np.full((HH,W,3),90.); g[h]=np.array([228,214,204.])*(.3+.7*np.abs(n@np.array([np.sin(A+.5)*.6,-np.cos(A+.5)*.7,.45])))[:,None]; gz=int(HH/2+cz*270*Z); 
        if gz<HH: g[gz:gz+1]=(60,150,90)
        im.paste(Image.fromarray(np.clip(g,0,255).astype(np.uint8)),((c%cols)*W,(c//cols)*HH)); ImageDraw.Draw(im).text(((c%cols)*W+5,(c//cols)*HH+4),f"{t:.2f}",fill=(255,255,255))
    im.save("z.jpg",quality=90)
