"""arm.py : lamellar armour, every plate a piece of its own, laid on the surfaces measured from the sculptures -> d/arm.npz (metres, bind pose)"""
import sys,numpy as np; import scipy.ndimage as nd; from scipy.spatial import cKDTree
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); un=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12); rg=np.random.default_rng(3); st=np.load("d/stand.npz"); PJ=st["P"]; bones=[str(b) for b in st["bones"]]; I=bones.index; YC=-.045
def iron(n): z=np.load(f"d/{n}_al.npz"); c=z["c"].astype(float)/255; mx,mn=c.max(1),c.min(1); sat=(mx-mn)/np.maximum(mx,.02); k=sat<.33; return z["v"][k].astype(float)
TS,FS=iron("torso"),iron("full"); FS=FS[np.hypot(FS[:,0],FS[:,1]-YC)<.36]; FS[:,2]=np.where(FS[:,2]<1.06,1.06-(1.06-FS[:,2])*1.183,FS[:,2])
def grid(a,b,r,A,B,q,sa,sb,wrap):          # percentile in cells, holes filled, smooth
    na,nb=len(A),len(B); ia=np.round((a-A[0])/(A[1]-A[0])).astype(int); ib=np.round((b-B[0])/(B[1]-B[0])).astype(int); ok=(ia>=0)&(ia<na)&(ib>=0)&(ib<nb); k=ia[ok]*nb+ib[ok]; o=np.argsort(k); k,rr=k[o],r[ok][o]; u,s=np.unique(k,return_index=True); G=np.full(na*nb,np.nan); e=np.r_[s[1:],len(k)]
    for c,x,y in zip(u,s,e):
        if y-x>2: G[c]=np.percentile(rr[x:y],q)
    G=G.reshape(na,nb); w=np.isfinite(G)*1.; g=np.where(w>0,G,0); m=("wrap" if wrap else "nearest","nearest")
    num,den=nd.gaussian_filter(g,(sa,sb),mode=m),nd.gaussian_filter(w,(sa,sb),mode=m); n2,d2=nd.gaussian_filter(g,(sa*5,sb*4),mode=m),nd.gaussian_filter(w,(sa*5,sb*4),mode=m); t=S_(den/.25); return num/np.maximum(den,1e-6)*t+n2/np.maximum(d2,1e-9)*(1-t)
TH=np.radians(np.arange(-180,180,3.))
def dense(B,Q,sel):          # the surface itself, not only its corners
    q=Q[sel[Q].any(1)]; return np.concatenate([(B[q]*np.array(w)[None,:,None]).sum(1) for w in [[(1-a)*(1-b),a*(1-b),a*b,(1-a)*b] for a in(0,.25,.5,.75,1) for b in(0,.25,.5,.75,1)]])
def most(a,b,r,A,Bb,wrap):          # the outermost of every cell, holes closed from the neighbours
    na,nb=len(A),len(Bb); ia=np.round((a-A[0])/(A[1]-A[0])).astype(int); ib=np.round((b-Bb[0])/(Bb[1]-Bb[0])).astype(int); ia=ia%na if wrap else ia; ok=(ia>=0)&(ia<na)&(ib>=0)&(ib<nb); G=np.zeros((na,nb)); np.maximum.at(G,(ia[ok],ib[ok]),r[ok]); i=nd.distance_transform_edt(G<=0,return_distances=False,return_indices=True); return G[tuple(i)]
def radial(V,z0,z1,lim,q=80):          # r(angle,height) round the trunk, both sides alike
    k=(V[:,2]>z0-.03)&(V[:,2]<z1+.03)&(np.abs(V[:,0])<lim); v=V[k]; v=np.r_[v,v*[-1,1,1]]; th=np.arctan2(v[:,0],-(v[:,1]-YC)); Z=np.arange(z0,z1+.005,.01); return Z,grid(th,v[:,2],np.hypot(v[:,0],v[:,1]-YC),TH,Z,q,2.,1.6,True)
class Round:
    def __init__(s,Z,R,add=0.): s.Z,s.R,s.add=Z,R,add
    def r(s,th,z):
        th,z=np.broadcast_arrays(np.asarray(th,float),np.asarray(z,float)); sh=th.shape; th,z=np.atleast_1d(th),np.atleast_1d(z); return np.reshape(nd.map_coordinates(s.R,[((th-TH[0])/(TH[1]-TH[0]))%len(TH),np.clip((z-s.Z[0])/.01,0,len(s.Z)-1)],order=3,mode="grid-wrap")+s.add,sh)
    def P(s,th,z): r=s.r(th,z); return np.stack([np.sin(th)*r,YC-np.cos(th)*r,z],-1)
    def N(s,th,z): e=.02; a=s.P(th+e,z)-s.P(th-e,z); b=s.P(th,z+.006)-s.P(th,z-.006); return un(np.cross(a,b))
Zt,Rt=radial(TS,1.06,1.50,.185); 
_B=st["B"].astype(float); _w=st["bw"]; _a=_w[:,[i for i,b in enumerate(bones) if b.startswith(("upperarm","lowerarm","wrist","finger","metac"))]].sum(1); _k=(_a<.35)&(_B[:,2]>1.0)&(_B[:,2]<1.56); _q=st['bf']; _q=_q[_k[_q].all(1)]; _v=dense(_B,_q,_k); _v=np.r_[_v,_v*[-1,1,1]]; _th=np.arctan2(_v[:,0],-(_v[:,1]-YC)); Rb=nd.gaussian_filter(most(_th,_v[:,2],np.hypot(_v[:,0],_v[:,1]-YC),TH,Zt,True),(1.,1.),mode=('wrap','nearest')); print("trunk let out by mm",((np.maximum(Rb+.019-Rt,0)).max()*1000).round(1)); Rt=nd.gaussian_filter(np.maximum(Rt,Rb+.019),(1.5,1.5),mode=("wrap","nearest")); tr=Round(Zt,Rt,.001); print("trunk half width / front / back at 1.10 1.25 1.40:",[(tr.P(np.radians(90.),z)[0].round(3),tr.P(0.,z)[1].round(3),tr.P(np.pi,z)[1].round(3)) for z in(1.1,1.25,1.4)])
Zs=np.arange(.44,1.12,.01); _t=np.clip((1.09-Zs)/.57,0,1.1); _q=_t**.85; sx=.168+.080*_q; sf=.156+.045*_q; _b=st['B'].astype(float); _bk=np.array([(_b[(np.abs(_b[:,2]-z)<.012)&(np.abs(_b[:,0])<.16)][:,1].max()-YC) if z>.80 else 0. for z in Zs]); sb=np.maximum.accumulate((np.maximum(.128+.082*_q,_bk+np.interp(Zs,[.95,1.06],[.036,.025])))[::-1])[::-1]; sb=nd.gaussian_filter1d(sb,4.,mode='nearest'); Rs=np.zeros((len(TH),len(Zs)))          # a cone with a soft flare
for j_ in range(len(Zs)): c_,s_=np.cos(TH),np.sin(TH); ry=np.where(c_>0,sf[j_],sb[j_]); Rs[:,j_]=(np.abs(s_/sx[j_])**2.35+np.abs(c_/ry)**2.35)**(-1/2.35)
Rs=nd.gaussian_filter1d(Rs,2.,axis=0,mode="wrap"); sk=Round(Zs,Rs,0.)
OUT=dict(iron=[],cord=[],rivet=[],leather=[],brass=[]); NV=dict.fromkeys(OUT,0)
def add(mat,V,F,part,**at):
    V=np.asarray(V,float).reshape(-1,3); F=np.asarray(F); OUT[mat].append((V,F+NV[mat],np.full(len(V),part,np.int16),{k:np.broadcast_to(np.asarray(x,float).reshape(-1) if np.size(x)>1 else x,(len(V),)).astype(np.float32) for k,x in at.items()})); NV[mat]+=len(V)
def quads(n,m,wrap=False): k=np.arange(n*m).reshape(n,m); j=np.roll(k,-1,1) if wrap else k[:,1:]; i=k if wrap else k[:,:-1]; return np.stack([i[:-1],j[:-1],j[1:],i[1:]],-1).reshape(-1,4)
# ---- one plate in its own cell: s across, t up
ns,nt=11,15; sg_=np.r_[0,.035,.09,np.linspace(.2,.8,5),.91,.965,1]; tg_=np.r_[0,.018,.05,np.linspace(.12,.88,9),.95,.982,1]; SG,TG_=np.meshgrid(sg_,tg_,indexing="ij"); ED=np.minimum(np.minimum(SG,1-SG)*.031,np.minimum(TG_,1-TG_)*.062); bev=np.clip(ED/.0016,0,1)**.5; cr=.0055/.031; dx=np.clip(cr-np.minimum(SG,1-SG),0,1)/cr; dy=np.clip(.0055/.062-TG_,0,1)/(.0055/.062); rnd=np.clip(np.hypot(dx,dy)-1,0,1)          # lower corners round
QF=quads(ns,nt); rim=np.r_[np.arange(nt)[::-1],np.arange(1,ns)*nt,(ns-1)*nt+np.arange(1,nt),(np.arange(ns-1)[::-1]*nt+nt-1)[:-1]]
def panel(S,cols,rows,part,top=None,bot=None,left=None,right=None,th=.0017,lay=.0032,h0=.0,cordrows=True,rivets=True,flip=False,name=""):
    """S(a,b)->P,N ; cols: edges across, rows: edges up (a and b in the panel's own measure); upper rows lie over the lower ones"""
    n=0
    for r in range(len(rows)-1):
        b0,b1=rows[r],rows[r+1]; H=b1-b0
        for c in range(len(cols)-1):
            a0,a1=cols[c],cols[c+1]; W=a1-a0; am=(a0+a1)/2; s=SG*(1+.16)-.08; t=TG_*(1+.13)-.10
            A=a0+W*s; Bb=b0+H*t
            if top is not None: lim=top(A)-.004; Bb=np.minimum(Bb,lim)
            if bot is not None: Bb=np.maximum(Bb,bot(A)+.004)
            if np.ptp(Bb)<H*.22: continue
            sq=np.where((TG_<.1),rnd,0); Bb=Bb+sq*H*.03; A=A+(am-A)*sq*.10
            P,N=S(A,Bb); wob=rg.normal(0,1,3)*[.00035,.00035,.0004]; h=h0+lay*(1-TG_)+.0011*SG*(1 if not flip else -1)+.0009*(1-(2*SG-1)**2)+wob[0]*(SG-.5)*2+wob[1]*(TG_-.5)*2+wob[2]; up=P+N*(h+th*bev-.0012*sq)[...,None]; dn=P+N*(h-.0004)[...,None]; V=np.r_[up.reshape(-1,3),dn.reshape(-1,3)[rim]]; k=ns*nt; m=len(rim); j=np.arange(m); F=np.r_[QF,np.stack([rim[j],rim[(j+1)%m],k+(j+1)%m,k+j],1)]; pid=rg.random(); add("iron",V,F,part,edge=np.r_[1-np.clip(ED/.0030,0,1).ravel(),np.ones(m)],pid=pid,ps=np.r_[SG.ravel(),SG.ravel()[rim]],pt=np.r_[TG_.ravel(),TG_.ravel()[rim]]); n+=1
            if rivets:
                for sx in(.27,.73):
                    for ty in(.115,.86):
                        i,j_=np.argmin(np.abs(sg_-sx)),np.argmin(np.abs(tg_-ty)); q=up[i,j_]; lo=np.ptp(Bb[:, :],axis=1).min()
                        if lo<H*.6 and ty>.5: continue
                        dome(q-N[i,j_]*.0003,N[i,j_],.0025,.0015,"rivet",part)
    if cordrows:
        for r in range(1,len(rows)-1):
            a=np.linspace(cols[0],cols[-1],int((abs(S(np.array([cols[0]]),np.array([rows[r]]))[0]-0).max()>0)*260)); b=np.full(len(a),rows[r]+.0035); ok=np.ones(len(a),bool)
            if top is not None: ok&=b<top(a)-.012
            if bot is not None: ok&=b>bot(a)+.012
            for g in np.split(np.flatnonzero(ok),np.flatnonzero(np.diff(np.flatnonzero(ok))>1)+1):
                if len(g)<8: continue
                P,N=S(a[g],b[g]); strip(P+N*(h0+lay+.0030),N,.0033,.0019,"cord",part)
    print(name,"plates",n); return n
def dome(c,n,r,h,mat,part,k=10):
    x=un(np.cross(n,[.31,.2,.93])); y=np.cross(n,x); a=np.arange(k)/k*2*np.pi; ring=lambda rr,hh:c+n*hh+rr*(np.cos(a)[:,None]*x+np.sin(a)[:,None]*y); V=np.r_[ring(r,0),ring(r*.94,h*.45),ring(r*.70,h*.82),ring(r*.34,h*.98),c[None]+n*h]; F=np.r_[quads(4,k,True),np.stack([3*k+np.arange(k),3*k+(np.arange(k)+1)%k,np.full(k,4*k),np.full(k,4*k)],1)]; add(mat,V,F,part,pid=rg.random())
def strip(P,N,w,t,mat,part,k=10,closed=False,wf=None,**at):
    """a band with round edges along P, lying on the surface with normals N"""
    n=len(P); T=un(np.gradient(P,axis=0)) if not closed else un(np.roll(P,-1,0)-np.roll(P,1,0)); B=un(np.cross(N,T)); N=np.cross(T,B); a=np.arange(k)/k*2*np.pi; ca,sa=np.cos(a),np.sin(a); sq=lambda x,p:np.sign(x)*np.abs(x)**p; u=sq(ca,.55); v=sq(sa,.75); ww=w if wf is None else w*wf[:,None]; V=P[:,None]+B[:,None]*(u*ww)[...,None]*1. if wf is None else P[:,None]+B[:,None]*(u[None]*ww)[...,None]; V=V+N[:,None]*(v*t)[None,:,None]; L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]
    F=quads(n,k,True)
    if closed: q=np.arange(k); F=np.r_[F,np.stack([(n-1)*k+q,(n-1)*k+(q+1)%k,(q+1)%k,q],1)]
    else: q=np.arange(k); c0=V[0].mean(0),V[-1].mean(0); V=np.r_[V.reshape(-1,3),[c0[0]],[c0[1]]]; F=np.r_[F,np.stack([(q+1)%k,q,np.full(k,n*k),np.full(k,n*k)],1),np.stack([(n-1)*k+q,(n-1)*k+(q+1)%k,np.full(k,n*k+1),np.full(k,n*k+1)],1)]
    l=np.repeat(L,k); uu=np.tile(u,n); 
    if not closed: l=np.r_[l,0,L[-1]]; uu=np.r_[uu,0,0]
    add(mat,V,F,part,len=l,across=uu,**at)
def edge(S,ab,part,w=.0085,t=.0024,h=.0062,riv=.030,closed=False,smooth=2.):
    """leather binding along a line (a,b) of a panel, with rivets"""
    ab=np.asarray(ab,float); P,_=S(ab[:,0],ab[:,1]); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]; n=max(int(L[-1]/.005),12); q=np.linspace(0,L[-1],n,endpoint=not closed); A=np.stack([np.interp(q,L,ab[:,c]) for c in(0,1)],1); m="wrap" if closed else "nearest"
    P,N=S(A[:,0],A[:,1]); P=nd.gaussian_filter1d(P,smooth,axis=0,mode=m) if closed else np.r_[P[:1],nd.gaussian_filter1d(P,smooth,axis=0,mode=m)[1:-1],P[-1:]]; N=un(nd.gaussian_filter1d(N,smooth,axis=0,mode=m)); strip(P+N*h,N,w,t,"leather",part,14,closed)
    if riv: 
        for i in np.linspace(3,n-4,max(int(L[-1]/riv),2)).astype(int): dome(P[i]+N[i]*(h+t*.9),N[i],.0036,.0019,"rivet",part,12)
# ================================================================= trunk
def St(a,b): return tr.P(a,b),tr.N(a,b)
def topz(th):          # the upper line: straight over the breast, cut out for the arms, higher at the back
    x=np.abs(np.sin(th)*tr.r(th,np.full(np.shape(th),1.40) if np.ndim(th) else 1.40)); d=np.degrees(np.abs((th+np.pi)%(2*np.pi)-np.pi)); f=1.462-.012*S_((x-.06)/.07); ah=1.338; w1=S_((d-38)/36.)*(d<90)+(d>=90)*(1-S_((d-108)/40.)); bk=1.487; base=np.where(d<90,f,bk); return base*(1-w1)+ah*w1
nc=34; cols=np.linspace(-np.pi,np.pi,nc+1); rows=np.linspace(1.096,1.096+.0612*6.4,1+int(6.4)+1)[:7]; rows=1.098+.0610*np.arange(8)
panel(St,cols,rows,0,top=topz,name="trunk")
t=np.linspace(-np.pi,np.pi,361)[:-1]; edge(St,np.c_[t,topz(t)-.004],0,closed=True,w=.0090)
Pc=np.linspace(1.098,1.452,80); P,N=St(np.zeros(80),Pc); strip(P+N*.0066,N,.0042,.0021,"cord",0)          # closing cord down the breast
for z_ in np.arange(1.125,1.45,.0305):          # its loops
    P,N=St(np.linspace(-.075,.075,9),np.full(9,z_)); strip(P+N*(.0066+.0022*np.cos(np.linspace(-1.5,1.5,9)))[:,None],N,.0022,.0016,"cord",0,8)
# ================================================================= skirts: two at the sides, an apron before and behind
def skirt(x0t,x0b,x1t,x1b,z1,z0,nc,nr,part,h0,name,front=True):
    """from the line x0 (front) to x1 (back); given as distance from the middle, top and bottom; side = sign of part"""
    sd=1 if part%2 else -1; zg=np.linspace(z0,z1,40); ang=lambda xt,xb,bk:np.array([ (lambda f:f)( (lambda q,z:(np.pi-np.arcsin(np.clip(q/sk.r(np.pi,z),-1,1))) if bk else np.arcsin(np.clip(q/sk.r(0.,z),-1,1)))(xb+(xt-xb)*(z-z0)/(z1-z0),z)) for z in zg]); T0,T1=ang(x0t,x0b,False),ang(x1t,x1b,True)
    f=lambda a,b:sd*(np.interp(b,zg,T0)+(np.interp(b,zg,T1)-np.interp(b,zg,T0))*a)
    def S(a,b): th=f(a,b); P=sk.P(th,b); N=sk.N(th,b); return P+N*h0,N
    c=np.linspace(0,1,nc+1); panel(S,c,np.linspace(z0,z1,nr+1),part,name=name,flip=sd<0); o=np.linspace(0,1,60); q=np.r_[np.c_[0*o,z1-(z1-z0)*o],np.c_[o,z0+0*o][1:],np.c_[0*o+1,z0+(z1-z0)*o][1:]]; edge(S,q,part,smooth=1.2); return S
def apron(w0,w1,z1,z0,nc,nr,part,back,h0,name):
    c_=np.pi if back else 0.
    def S(a,b): x=(w1+(w0-w1)*(b-z0)/(z1-z0))*a; r=sk.r(np.full(np.shape(b),c_),b); th=c_+np.arcsin(np.clip(x/r,-1,1))*(1 if not back else -1); P=sk.P(th,b); N=sk.N(th,b); return P+N*h0,N
    panel(S,np.linspace(-1,1,nc+1),np.linspace(z0,z1,nr+1),part,name=name); o=np.linspace(0,1,40); q=np.r_[np.c_[0*o-1,z1-(z1-z0)*o],np.c_[-1+2*o,z0+0*o][1:],np.c_[0*o+1,z0+(z1-z0)*o][1:]]; edge(S,q,part,smooth=1.2)
apron(.060,.072,1.085,.770,5,5,2,False,-.010,"apron front"); apron(.060,.070,1.085,.80,5,5,4,True,-.010,"apron back")
for part in(11,10): skirt(.048,.066,.045,.055,1.088,.520,17,9,part,.0,"skirt "+str(part))
# ================================================================= shoulder guards
for sd,part in((1,21),(-1,20)):
    C=np.array([.155,-.040,1.395]); V=TS*[sd,1,1]; V=np.r_[V,TS*[-sd,1,1]]; q=V-C; k=(V[:,0]>.13)&(V[:,2]>1.30)&(np.abs(q[:,1])<.115); q=q[k]; ps=np.arctan2(q[:,0],q[:,2]); rr=np.hypot(q[:,0],q[:,2]); k=rr>.055; PS=np.radians(np.arange(-44,126,3.)); YS=np.arange(-.110,.1101,.006); G=grid(ps[k],q[k][:,1],rr[k],PS,YS,88,1.8,1.8,False)
    _s=(st['B'][:,0]*sd>.10)&(st['B'][:,2]>1.25); vb=dense(st['B'].astype(float),st['bf'],_s)*[sd,1,1]-C; kb=(vb[:,2]>-.12)&(np.abs(vb[:,1])<.115); vb=vb[kb]; Gb=nd.gaussian_filter(most(np.arctan2(vb[:,0],vb[:,2]),vb[:,1],np.hypot(vb[:,0],vb[:,2]),PS,YS,False),.8,mode='nearest'); print("guard let out by mm",(np.maximum(Gb+.026-G,0).max()*1000).round(1)); need=Gb+.027; G=nd.gaussian_filter(need,(2.2,2.),mode='nearest')
    for _ in range(4): G=nd.gaussian_filter(G+np.maximum(need-G,0)*1.3,(1.2,1.2),mode='nearest')
    if sd>0: print("shoulder r mm over angle at y=0",[int(G[i,len(YS)//2]*1000) for i in range(0,len(PS),5)],"at the front edge",[int(G[i,3]*1000) for i in range(0,len(PS),5)])
    def raw(a,b): r=nd.map_coordinates(G,[(a-PS[0])/(PS[1]-PS[0]),(b-YS[0])/.006],order=3,mode="nearest")+.002; return np.stack([sd*(C[0]+np.sin(a)*r),C[1]+b,C[2]+np.cos(a)*r],-1)
    def Sg(a,b):          # a: front to back, b: 0 at the lower edge .. up along the arm
        y=a; an=AL(b); P=raw(an,y); e=.004; d1=raw(an,y+e)-raw(an,y-e); d2=raw(an-.03,y)-raw(an+.03,y); N=un(np.cross(d1,d2)); N*=np.sign((N*(P-[sd*C[0]*.9,C[1],C[2]-.05])).sum(-1,keepdims=True)); return P,N
    aa=np.radians(np.linspace(-13,104,90)); Lp=raw(aa,0*aa); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(Lp,axis=0),axis=1))]; tot=L[-1]; AL=lambda b:np.interp(tot-np.asarray(b),L,aa); 
    if sd>0: print("shoulder guard long",tot.round(3))
    hw=lambda b:.072+.020*S_(1.15-np.asarray(b)/tot)
    def S2(a,b): return Sg(a*hw(b)+.004,b)
    panel(S2,np.linspace(-1,1,7),np.linspace(.004,tot-.004,6),part,name="shoulder",flip=sd<0); o=np.linspace(0,1,50); q=np.r_[np.c_[-1+2*o,0*o+tot],np.c_[0*o+1,tot-tot*o][1:],np.c_[1-2*o,0*o][1:],np.c_[0*o-1,tot*o][1:-1]]; edge(S2,q,part,closed=True,smooth=1.6)
# ================================================================= straps over the shoulders
SA=np.load("d/torso_al.npz"); sv=SA["v"].astype(float); sv=np.r_[sv,sv*[-1,1,1]]; B0=st["B"].astype(float)
for sd,part in((1,31),(-1,30)):
    ys=np.linspace(-.190,.092,60); zz=[]
    for y in ys: k=(np.abs(sv[:,0]-(.102+.012*np.exp(-((y+.03)/.07)**2)))<.016)&(np.abs(sv[:,1]-y)<.006)&(sv[:,2]>1.30); zz.append(np.percentile(sv[k,2],90) if k.sum()>8 else np.nan)
    bt=np.array([ (lambda q:q[:,2].max() if len(q) else 0.)(B0[(np.abs(np.abs(B0[:,0])-.106)<.022)&(np.abs(B0[:,1]-y)<.009)&(B0[:,2]<1.60)]) for y in ys]); zz=np.maximum(np.where(np.isfinite(zz),zz,0),bt+.016); zz=np.where(zz>1.2,zz,np.nan); ok=np.isfinite(zz); zz=np.interp(ys,ys[ok],zz[ok]); zz=nd.gaussian_filter1d(nd.median_filter(zz,7),2.5)
    f0,b0=tr.P(np.arcsin(.098/.19),1.405),tr.P(np.pi-np.arcsin(.098/.16),1.425); path=np.c_[.102+.012*np.exp(-((ys+.03)/.07)**2),ys,zz+.006]; m=(ys>f0[1]+.012)&(ys<b0[1]-.010); path=np.r_[[f0-[0,.009,0]],[f0+[0,-.006,.030]],path[m],[b0+[0,.008,.022]],[b0+[0,.010,-.012]]]; L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]; q=np.linspace(0,L[-1],90); Pp=np.stack([np.interp(q,L,path[:,c]) for c in range(3)],1); Pp=np.r_[Pp[:1],nd.gaussian_filter1d(Pp,3.,axis=0,mode="nearest")[1:-1],Pp[-1:]]; T=un(np.gradient(Pp,axis=0)); side=np.array([1.,0,0])+0*T; N=un(np.cross(side,T)); N*=np.sign(N[:,2:3]+.3*0+1e-9); N=np.where(np.abs(T[:,2:3])>.8,np.sign((Pp-[.1,YC,1.4])[:,1:2])*np.abs(N)*[0,1,0]+N*[1,0,1],N); N=un(nd.gaussian_filter1d(N,2,axis=0,mode="nearest")); Pp=Pp*[sd,1,1]; N=N*[sd,1,1]; strip(Pp,N,.021,.0028,"leather",part,16)
    for u in(.020,.9): i=int(u*89)+2; dome(Pp[i]+N[i]*.0026,N[i],.0085,.0038,"brass",part,24)
# ================================================================= belt: a broad one with a narrow one over it
def Sb(a,b):          # leans on the cuirass above and on the skirts below
    sm=lambda q:nd.gaussian_filter1d(q,2.5,mode='wrap') if np.size(q)>40 else q
    rt=sm(tr.r(a,np.full(np.shape(a),1.122)))+.0098; rb=sm(sk.r(a,np.full(np.shape(a),1.072)))+.0098; rt=np.maximum(rt,rb-.030); r=rb+(rt-rb)*np.clip((b-1.066)/.056,0,1); th=a; P=np.stack([np.sin(th)*r,YC-np.cos(th)*r,b],-1); N=un(np.stack([np.sin(th),-np.cos(th)*1.1,(rb-rt)/.056],-1)); return P,N
t=np.linspace(-np.pi,np.pi,241)[:-1]; P,N=Sb(t,0*t+1.094); P=nd.gaussian_filter1d(P,3,axis=0,mode="wrap"); strip(P,N,.0315,.0034,"leather",40,22,True); strip(P+N*.0052+[0,0,.0],N,.0135,.0026,"leather",41,16,True)
for s_ in(-1,1): strip(P+N*.0032+np.cross(N,un(np.gradient(P,axis=0)))*np.sign(np.cross(N,un(np.gradient(P,axis=0)))[:,2:3])*s_*.0275,N,.0016,.0012,"cord",40,6,True)
for i in range(6,240,12):
    if min(i,240-i)>0 and abs(i-120)>10: dome(P[i]+N[i]*.0078,N[i],.0042,.0022,"brass",41,14)
# bronze hook: a slender curved bar with a round button, a small beast-free head turned back
c,n=P[120]+N[120]*.0085,N[120]; x=np.array([1.,0,0]); u=np.linspace(0,1,40); px=-.050+.100*u; pz=.0035*np.sin(u*np.pi); py=.004+.0085*np.sin(u*np.pi)**.8+.010*S_((u-.90)/.1); w=.0052+.0075*np.exp(-((u-.34)/.20)**2)-.0022*S_((u-.75)/.2); H_=c+x*px[:,None]+n*py[:,None]+np.array([0,0,1.])*pz[:,None]; T_=un(np.gradient(H_,axis=0)); N_=un(n-T_*(T_@n)[:,None]); strip(H_,N_,1.,.0036,"brass",41,18,wf=w)
hk=H_[-1]; u=np.linspace(0,np.pi*1.05,16); G_=hk+x*(.0055*np.sin(u))[:,None]-n*(.0055*(1-np.cos(u)))[:,None]; strip(G_,un(np.cross(np.gradient(G_,axis=0),[0,0,1.])),.0036,.0030,"brass",41,12); dome(H_[13]+N_[13]*.0030,N_[13],.0068,.0042,"brass",41,24)
dome(c-n*.002+x*.050,n,.0115,.005,"brass",41,24)
# the end of the belt hangs down
a0=-.52; zs=np.linspace(1.094,.93,30); E=np.stack([Sb(np.full(1,a0),np.array([1.094]))[0][0] for _ in zs]); nn=Sb(np.array([a0]),np.array([1.]))[1][0]; r_=sk.P(np.full(30,a0),zs); E=np.c_[r_[:,0],r_[:,1],zs]+nn*(.0195-.003*np.linspace(0,1,30))[:,None]; E[0]=P[int((a0+np.pi)/(2*np.pi)*240)]+nn*.008; E[1:]=nd.gaussian_filter1d(E,2,axis=0,mode="nearest")[1:]; strip(E,np.tile(nn,(30,1)),.0135,.0024,"leather",42,14)
# ================================================================= bracers
bw=st["bw"]; ar={s_:bw[:,[i for i,b in enumerate(bones) if b.endswith(s_) and b.startswith(("lowerarm","wrist"))]].sum(1) for s_ in(".L",".R")}
for sd,S_n,part in((1,".L",51),(-1,".R",50)):
    a,b=PJ[I("lowerarm01"+S_n)],PJ[I("wrist"+S_n)]; d=un(b-a); Lg=np.linalg.norm(b-a); e1=un(np.array([sd,0,0])-d*(d[0]*sd)); e2=np.cross(d,e1); v=B0[ar[S_n]>.5]-a; h=v@d; ph=np.arctan2(v@e2,v@e1); rr=np.hypot(v@e1,v@e2); hs=np.linspace(.40,1.0,34)*Lg; pa=np.linspace(-np.pi,np.pi,49)[:-1]; R_=np.array([[np.percentile(rr[(np.abs(h-q)<.012)&(np.abs((ph-p+np.pi)%(2*np.pi)-np.pi)<.3)],70) if ((np.abs(h-q)<.012)&(np.abs((ph-p+np.pi)%(2*np.pi)-np.pi)<.3)).sum()>1 else np.nan for p in pa] for q in hs]); R_=np.where(np.isfinite(R_),R_,np.nanmean(R_,1,keepdims=True)); R_=nd.gaussian_filter(R_,(2.,2.),mode=("nearest","wrap")); f_=np.linspace(0,1,34); R_=R_+(.0105+.0085*np.exp(-f_/.07)+.0025*np.exp(-(1-f_)/.06))[:,None]; X=a+d*hs[:,None,None]+(e1*np.cos(pa)[:,None]+e2*np.sin(pa)[:,None])[None]*R_[...,None]; C_=a+d*hs[:,None,None]; Nn=un(X-C_); out,inn=X,X-Nn*.0032; V=np.r_[out.reshape(-1,3),inn.reshape(-1,3)]; F=quads(34,48,True); k=34*48; q=np.arange(48); q1=(q+1)%48; F=np.r_[F,F[:,::-1]+k,np.stack([q1,q,q+k,q1+k],1),np.stack([33*48+q,33*48+q1,33*48+q1+k,33*48+q+k],1)]; add("leather",V,F,part,len=np.tile(np.repeat(hs,48),2),across=np.tile(np.tile(pa/np.pi,34),2))
    for i_,w_ in((0,.0042),(33,.0036),(8,.0060),(25,.0060)):
        Pq,Nq=X[i_],Nn[i_]; strip(Pq+Nq*.0016,Nq,w_,.0019,"leather",part,12,True)
        if i_ in(8,25): j_=6 if sd>0 else 18; dome(Pq[j_]+Nq[j_]*.0034,Nq[j_],.0070,.0026,"brass",part,20)
    for i_ in range(2,32,2):          # laced on the inside
        A_,B_=X[i_,30]+Nn[i_,30]*.0016,X[i_+1,33]+Nn[i_+1,33]*.0016; m_=(A_+B_)/2+Nn[i_,31]*.0022; Q=np.stack([A_,m_,B_]); Q=np.stack([np.interp(np.linspace(0,2,9),[0,1,2],Q[:,c]) for c in range(3)],1); strip(Q,np.tile(Nn[i_,31],(9,1)),.0016,.0012,"cord",part,6)
R={}
for m,L in OUT.items():
    R[m+"_v"]=np.concatenate([a for a,_,_,_ in L]).astype(np.float32); R[m+"_f"]=np.concatenate([b for _,b,_,_ in L]).astype(np.int32); R[m+"_p"]=np.concatenate([c for _,_,c,_ in L])
    for k in L[0][3]: R[m+"_"+k]=np.concatenate([d.get(k,np.zeros(len(a),np.float32)) for a,_,_,d in L])
    print(m,len(L),"pieces",len(R[m+"_v"]),"points")
np.savez("d/arm.npz",**R); np.savez("d/surf.npz",Gs=G,PS=PS,YS=YS,Cs=C,Zt=Zt,Rt=Rt,Zs=Zs,Rs=Rs,TH=TH,YC=YC)
