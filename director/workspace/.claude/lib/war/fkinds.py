"""fkinds.py : the fires. Local frame: x = length of the boat (bow at +x), z up from the water (or from the deck for planks), metres. mask(X,Y,Z,t) -> strength, moment of catching fire, solid"""
import numpy as np
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
def lump(X,Y,s=1.,seed=0): r=np.random.default_rng(seed); o=0.
def waves(X,Y,seed,f,n=9):
    r=np.random.default_rng(seed); o=0.
    for _ in range(n): a=r.uniform(0,6.28); k=f*r.uniform(.5,1.6); o=o+np.sin((X*np.cos(a)+Y*np.sin(a))*k+r.uniform(0,6.28))
    return o/np.sqrt(n)
def hull(X,Y,Z,L,B,D,up=1.5):          # solid boat: half length, half breadth, height of the side
    u=np.clip(np.abs(X)/L,0,1); w=B*(1-u**4)**.5; d=D+up*u**3; return (np.abs(X)<L)&(np.abs(Y)<w)&(Z<d)
def fireboat(X,Y,Z,t):
    top=1.15+1.25*np.sqrt(np.clip(1-(np.abs(X)/6.0)**3,0,1))*np.sqrt(np.clip(1-(Y/1.55)**2,0,1))+.18*waves(X,Y,3,2.2); load=(np.abs(X)<5.9)&(np.abs(Y)<1.5)&(Z<top); s=hull(X,Y,Z,7.,1.7,1.0)|(load&(Z<top-.45)); m=load&(Z>top-.45)&(Z>.9); rim=(~s)&hull(X,Y,Z-.35,6.6,1.75,1.0,1.4)&(Z>.8); m=m*1.+rim*.0
    return m*(.75+.25*waves(X,Y,8,1.5)),(np.abs(X-4.)*.10+np.abs(Y)*.15)*1.,s
def ship(seed,part):
    def f(X,Y,Z,t):
        hl=hull(X,Y,Z,14.,3.6,2.4,1.4); d1=(np.abs(X+2.)<8.0)&(np.abs(Y)<2.9)&(Z<5.2); d2=(np.abs(X+2.5)<5.2)&(np.abs(Y)<2.3)&(Z<8.0); d3=(np.abs(X+3.)<2.2)&(np.abs(Y)<1.5)&(Z<10.4); s=hl|d1|d2|d3; g=.6
        near=hull(X,Y,Z-g,14.3,3.9,2.4,1.4)|((np.abs(X+2.)<8.0+g)&(np.abs(Y)<2.9+g)&(Z<5.2+g))|((np.abs(X+2.5)<5.2+g)&(np.abs(Y)<2.3+g)&(Z<8.0+g))|((np.abs(X+3.)<2.2+g)&(np.abs(Y)<1.5+g)&(Z<10.4+g)); w=waves(X,Y,seed,.45)+waves(Z*1.3,X,seed+1,.5); m=(near&~s&(Z>2.0))*np.clip(.35+part+.55*w,0,1)
        return m,np.zeros(1)-9.,s
    return f
def sail(X,Y,Z,t):          # mat sail 6.4 wide, 7.4 high, foot at z 1.2 ; burns from one low place outwards (sailtime)
    a=sailtime(X,Z); on=(np.abs(X)<3.2)&(Z>1.2)&(Z<8.6); th=np.abs(Y)<.06; live=on&(a>t); edge=on&(np.abs(Y)<.14)&(a<t)&(a>t-1.1); return edge*1.,np.where(edge,a-1.,a),live&th
def sailtime(X,Z):
    X,Z=np.asarray(X,float),np.asarray(Z,float); r=np.hypot((X+.7)*1.15,np.where(Z>2.9,(Z-2.9)*.62,(2.9-Z)*1.5)); return np.maximum(r*.62+.16*waves(X,Z,5,2.4)+.07*waves(X,Z,6,7.)-.1,0.)
def planks(X,Y,Z,t):          # deck 12 x 3.2 at z 0.5, the fire runs to +x
    a=plankstime(X,Y); deck=(np.abs(Y)<1.6)&(Z<.5); m=(np.abs(Y)<1.55)&(Z>=.5)&(Z<.62)&(X>-5.7)&(X<6.6); pa=np.clip(.55+.6*waves(X,Y,4,2.1),0,1); new=np.clip(1-(t-a)/1.4,0,1); return m*np.clip(pa+new,0,1),a,deck
def plankstime(X,Y): return (X+6.)/2.3+.22*waves(X,Y,9,1.7)+.25*(np.abs(Y)/1.6)**2
def torch(X,Y,Z,t): r=np.hypot(X,Y); s=(r<.032)&(Z<.10); m=(r<.040)&(Z<.122)&(Z>.05)&~s; return m*1.,np.zeros(1)-9.,s
def column(X,Y,Z,t): m=(np.abs(X)<9)&(np.abs(Y)<4)&(Z<5); return m*np.clip(.5+.5*waves(X,Y,3,.35),0,1),np.zeros(1)-9.,np.zeros(1,bool)
def incense(X,Y,Z,t):          # smoke out of the openings of a hill censer: three threads
    m=0.
    for x,y in((-.012,.004),(.014,-.006),(.001,.013)): m=np.maximum(m,np.clip(1.25-np.hypot(X-x,Y-y)/.0052,0,1))
    return m*(Z<.012),np.zeros(1)-9.,np.zeros(1,bool)
_FL={}
def bannerfire(X,Y,Z,t):          # the burning banner of a25: flags.Flag("banner","strong",..,phase=2,burn=dict(t0=.3,at=(.7,.85),speed=.5)) ; origin = top of the cloth, z shifted by 3.6
    import os
    if not _FL: d=next(p for p in("flagsim","nature/flagsim") if os.path.isdir(p)); z=np.load(d+"/banner_strong_2.npz"); _FL["x"]=z["lo"]+z["x"].astype(np.float32)*(z["hi"]-z["lo"])/65535
    x=_FL["x"][int(np.clip(round(t*24),0,len(_FL["x"])-1))]; nu,nv=x.shape[:2]; u,v=np.meshgrid(np.linspace(0,1,nu),np.linspace(0,1,nv),indexing="ij"); dx,dz=(u-.7)*1.55,(v-.85)*3.1; a=np.hypot(dx,np.where(dz<0,dz*.55,dz*1.3))/.5; e=(a<t-.3+.05)&(a>t-.3-.16); S=(X.shape[0],Y.shape[1],Z.shape[2]); m=np.zeros(S,np.float32); h=X[1,0,0]-X[0,0,0]; o=np.array([X[0,0,0],Y[0,0,0],Z[0,0,0]])
    from scipy.ndimage import zoom,maximum_filter
    X3=np.stack([zoom(x[...,c],6,order=1) for c in range(3)],-1); E=zoom(e.astype(np.float32),6,order=1)>.5; q=np.round((X3[E]+[0,0,3.6]-o)/h).astype(int); ok=((q>=2)&(q<np.array(S)-2)).all(1); q=q[ok]
    if len(q): m[q[:,0],q[:,1],q[:,2]]=1; lo,hi=np.maximum(q.min(0)-3,0),q.max(0)+4; w=tuple(slice(a,b) for a,b in zip(lo,hi)); m[w]=maximum_filter(m[w],2)
    return m,np.zeros(1)-9.,np.zeros(1,bool)
K=dict(
incense=dict(box=((-.13,.17),(-.12,.12),(0,1.15)),h=.0030,frames=168,wind=(.008,.003,0),mask=incense,lam=.9,life=1.,cool=.35,buoy=5.,heavy=-.7,soot=0.,fade=.12,turb=.16,tf=7.,thr=-1.5,nf=20.,nr=2.,gust=.8,push=0.,conf=.35,sub=2,pre=200,lamps=1,seed=9,sc=.12),
incturn=dict(box=((-.15,1.05),(-.15,.22),(0,1.15)),h=.0036,frames=168,wind=(.018,.006,0),windf=lambda t:(lambda q:(.008+.34*q,.003+.05*q,0))(float(S_((t-1.2)/2.2))),mask=incense,lam=.9,life=1.,cool=.35,buoy=5.,heavy=-.7,soot=0.,fade=.14,turb=.4,tf=7.,thr=-1.5,nf=20.,nr=2.,gust=.9,push=0.,conf=.5,sub=2,pre=120,lamps=1,seed=9,sc=.12),
banner=dict(box=((-.5,3.9),(-1.5,1.5),(0,6.2)),h=.019,frames=132,wind=(5.,.3,0),mask=bannerfire,moving=1,life=.50,cool=1.8,buoy=15.,soot=.6,fade=.8,turb=9.,tf=1.6,thr=.0,nf=4.,nr=4.,gust=.5,push=1.5,conf=2.5,sub=4,pre=1,lamps=2,seed=12,sc=.5),
fireboat=dict(box=((-8.5,17.5),(-6.4,6.4),(0,19.)),h=.046,frames=132,wind=(3.2,.5,0),mask=fireboat,life=3.5,cool=.34,buoy=27.,soot=1.0,fade=.22,turb=14.,tf=.6,thr=-.02,nf=.7,nr=1.9,gust=.45,push=5.,conf=3.5,sub=4,pre=1,lamps=3,seed=1),
bigA=dict(box=((-36.,20.),(-30.,12.),(0,46.)),h=.125,frames=168,wind=(-4.2,-4.2,0),mask=ship(11,.28),life=4.8,cool=.25,buoy=27.,soot=.42,fade=.14,turb=22.,tf=.42,thr=.0,nf=.6,nr=1.5,gust=.4,push=3.5,conf=5.,sub=3,pre=84,lamps=4,seed=2,sc=3.),
bigB=dict(box=((-36.,20.),(-30.,12.),(0,46.)),h=.125,frames=168,wind=(-4.2,-4.2,0),mask=ship(37,.08),life=4.4,cool=.27,buoy=26.,soot=.62,fade=.14,turb=22.,tf=.45,thr=.05,nf=.65,nr=1.6,gust=.5,push=3.5,conf=5.,sub=3,pre=84,lamps=4,seed=5,sc=3.),
sail=dict(box=((-4.6,4.6),(-2.,6.),(0,14.)),h=.036,frames=132,wind=(.4,3.0,0),mask=sail,moving=1,life=1.3,cool=.8,buoy=18.,soot=.8,fade=.4,turb=6.,tf=.8,thr=-.2,nf=1.6,nr=2.2,gust=.4,push=.8,conf=2.,sub=3,pre=1,lamps=2,seed=3),
planks=dict(box=((-7.,7.8),(-2.8,3.6),(0,6.4)),h=.030,frames=144,wind=(2.2,.8,0),mask=planks,moving=1,life=1.5,cool=.7,buoy=20.,soot=.7,fade=.5,turb=5.,tf=1.,thr=-.05,nf=1.9,nr=2.4,gust=.5,push=3.,conf=2.,sub=3,pre=1,lamps=4,seed=4,sc=.6),
torch=dict(box=((-.26,.30),(-.24,.24),(0,.92)),h=.0056,frames=144,wind=(.22,.06,0),mask=torch,life=.27,cool=3.2,buoy=10.,soot=.25,fade=1.6,turb=3.2,tf=9.,thr=-.35,nf=22.,nr=14.,gust=.7,push=2.,conf=1.6,sub=3,pre=40,lamps=1,seed=6,sc=.07),
column=dict(box=((-120.,30.),(-40.,40.),(0,150.)),h=.5,frames=240,wind=(-3.2,.3,0),mask=column,lam=.9,life=2.3,cool=.03,buoy=7.,heavy=-.5,soot=0.,fade=.012,turb=7.,tf=.06,thr=-.5,nf=.16,nr=.8,gust=.35,push=.6,conf=1.4,sub=2,pre=1100,lamps=1,seed=8,sc=9.))
def get(k): return dict(K[k])
