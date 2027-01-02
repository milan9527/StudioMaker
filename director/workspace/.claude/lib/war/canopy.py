"""canopy.py : the red cloth laid over hoops and brushwood (position based, run once here) -> canopy.npz"""
import numpy as np,sys; sys.path.insert(0,"."); import ship; from geo import *; rng=np.random.default_rng(4); h=ship.Hull("meng"); D=float(h.zs(.5))-.06; y0,y1=-3.9,4.3; ny,nx=236,112; W0=float(h.bg(.5))+.03; top=D+1.98
arch=lambda x,hh,w:hh*np.maximum(1-np.abs(x/w)**2.6,0)**.55          # a hoop
hy=y0+(y1-y0)*np.arange(6)/5; bx=rng.uniform(-.9,.9,60); by=rng.uniform(y0+.3,y1-.3,60); bh=rng.uniform(.0,.34,60); br=rng.uniform(.12,.3,60)
def under(P):          # height of what lies below
    x,y=P[:,0],P[:,1]; near=np.abs(y[:,None]-hy).min(1); hoop=np.where(near<.05,arch(x,top-D-.03,W0-.06),0); end=S_((y-y0+.15)/1.3)*S_((y1+.15-y)/1.3); load=arch(x,1.66,1.34)*(.45+.55*end); b=(bh*np.exp(-((x[:,None]-bx)**2+(y[:,None]-by)**2)/br**2)).max(1)*(np.abs(x)<1.1)*(load>.5); return D+np.maximum(np.maximum(hoop,load+b*end),0.)
Lx=4.05; Ly=y1-y0+1.15; u=np.linspace(-.5,.5,nx)*Lx; v=np.linspace(-.5,.5,ny)*Ly+(y0+y1)/2; V,U=np.meshgrid(v,u,indexing="ij"); G=np.stack([V,U,0*U],-1); dx,dy=Lx/(nx-1),Ly/(ny-1)
# start: along the arch section
th=np.linspace(-1,1,400); ax=np.sin(th*np.pi/2)*W0; az=arch(ax,top-D,W0+.001)+.03; sl=np.r_[0,np.cumsum(np.hypot(np.diff(ax),np.diff(az)))]; sl-=sl[-1]/2; q=np.clip(U,sl[0],sl[-1]); X=np.stack([np.interp(q,sl,ax),V*.985+(y0+y1)/2*.015,D+np.interp(q,sl,az)-(np.abs(U)-np.abs(q))],-1); X+=rng.normal(0,.004,X.shape); Xp=X.copy()
tie=np.linspace(5,ny-6,10).astype(int); pin=np.zeros((ny,nx),bool); pin[tie,2]=pin[tie,-3]=True; T=X.copy(); 
for g,c in((-1,2),(1,-3)): yy=T[tie,c,1]; T[tie,c]=np.stack([g*(h.bg(h.t(yy))+.05),yy,h.zs(h.t(yy))-.02],1)
E_=[((slice(None,-1),slice(None)),(slice(1,None),slice(None)),dy,1.),((slice(None),slice(None,-1)),(slice(None),slice(1,None)),dx,1.),((slice(None,-1),slice(None,-1)),(slice(1,None),slice(1,None)),np.hypot(dx,dy),.35),((slice(None,-1),slice(1,None)),(slice(1,None),slice(None,-1)),np.hypot(dx,dy),.35),((slice(None,-2),slice(None)),(slice(2,None),slice(None)),2*dy,.10),((slice(None),slice(None,-2)),(slice(None),slice(2,None)),2*dx,.10)]
w=np.where(pin,0.,1.)[...,None]
for it in range(380):
    vel=(X-Xp)*.955; Xp=X.copy(); X=X+vel*w; X[...,2]-=.0016*w[...,0]
    for k in range(5):
        C=np.zeros_like(X); n=np.zeros((ny,nx,1))
        for a,b,L,s_ in E_: d=X[b]-X[a]; l=np.linalg.norm(d,axis=-1,keepdims=True); c=s_*.5*(1-L/np.maximum(l,1e-6))*d; c=np.where((s_<.3)&(l>L),c*.2,c); C[a]+=c; C[b]-=c; n[a]+=s_; n[b]+=s_
        X=X+C/np.maximum(n,1)*1.7*w; X[pin]=T[pin]
        P=X.reshape(-1,3); H=under(P); bad=P[:,2]<H+.008; P[bad,2]=H[bad]+.008; side=np.abs(P[:,0])<1.43; lo=(P[:,2]<D+1.0)&side&(np.abs(P[:,0])>.9); P[lo,0]=np.sign(P[lo,0])*np.maximum(np.abs(P[lo,0]),1.43); X=P.reshape(ny,nx,3)
    hit=(bad.reshape(ny,nx)); Xp[hit]=Xp[hit]*.3+X[hit]*.7
np.savez("canopy.npz",X=X.astype(np.float32),G=G.astype(np.float32),tie=tie); print("edge stretch",np.percentile(np.linalg.norm(np.diff(X,axis=0),axis=-1)/dy,[2,50,98]).round(3),X.min((0,1)).round(2),X.max((0,1)).round(2))
