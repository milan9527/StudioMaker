"""geo.py : geometry kit of the sets. A Bag collects pieces per material (each piece with its own grain coordinates), make() turns it into few meshes.
attributes on every mesh: g = (along the grain, across, depth) in metres with an offset per piece, pid = number 0..1 of the piece, edge = 1 on worn edges"""
import numpy as np,math
un=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12); S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
def grid(n,m,wrap=False): k=np.arange(n*m).reshape(n,m); j=np.roll(k,-1,1) if wrap else k[:,1:]; i=k if wrap else k[:,:-1]; return np.stack([i[:-1],j[:-1],j[1:],i[1:]],-1).reshape(-1,4)
def frames(P,up=None,wrap=False):
    P=np.asarray(P,float); T=un(np.gradient(P,axis=0)) if not wrap else un(np.roll(P,-1,0)-np.roll(P,1,0)); a=np.zeros_like(P); a0=np.array(up if up is not None else ([0,0,1.] if abs(T[0,2])<.9 else [1.,0,0]),float); a[0]=un(a0-T[0]*(T[0]@a0))
    for i in range(1,len(P)): a[i]=un(a[i-1]-T[i]*(T[i]@a[i-1]))
    return T,a,np.cross(T,a)
def smooth_line(P,n):
    """a smooth curve with n points through the given ones"""
    P=np.asarray(P,float); d=np.linalg.norm(np.diff(P,axis=0),axis=1); t=np.r_[0,np.cumsum(d)]; m=np.gradient(P,t,axis=0) if len(P)>2 else np.repeat((P[1]-P[0])[None]/d[0],2,0); q=np.linspace(0,t[-1],n); i=np.clip(np.searchsorted(t,q,"right")-1,0,len(d)-1); h=d[i][:,None]; u=((q-t[i])/d[i])[:,None]; return (2*u**3-3*u**2+1)*P[i]+(u**3-2*u**2+u)*h*m[i]+(-2*u**3+3*u**2)*P[i+1]+(u**3-u**2)*h*m[i+1]
def sag(a,b,d,n=24): a,b=np.asarray(a,float),np.asarray(b,float); t=np.linspace(0,1,n)[:,None]; return a+(b-a)*t-np.array([0,0,1.])*d*4*t*(1-t)
class Bag:
    def __init__(s,seed=0,lod=0): s.r=np.random.default_rng(seed); s.d={}; s.lod=lod
    def add(s,mat,V,F,g,pid,edge=0.,smooth=True):
        V=np.asarray(V,float).reshape(-1,3); F=np.asarray(F,np.int64).reshape(-1,4); n=len(V); D=s.d.setdefault(mat,dict(V=[],F=[],g=[],p=[],e=[],s=[],n=0)); D["V"].append(V); D["F"].append(F+D["n"]); D["g"].append(np.asarray(g,float).reshape(-1,3)); D["p"].append(np.broadcast_to(np.asarray(pid,float),(n,))); D["e"].append(np.broadcast_to(np.asarray(edge,float),(n,))); D["s"].append(np.broadcast_to(smooth,(len(F),))); D["n"]+=n
    def merge(s,o,M=None,mats=None):
        """another bag put in with a 4x4 matrix"""
        M=np.eye(4) if M is None else M
        for k,D in o.d.items():
            for V,F,g,p,e,sm,n0 in zip(D["V"],D["F"],D["g"],D["p"],D["e"],D["s"],np.r_[0,np.cumsum([len(v) for v in D["V"]])[:-1]]): s.add((mats or {}).get(k,k),V@M[:3,:3].T+M[:3,3],F-n0,g,p,e,sm)
    def off(s,n): return np.stack([s.r.random(n)*60,s.r.random(n)*23,s.r.random(n)*9],1)
    # ------------------------------------------------ straight timbers, many at once
    def beams(s,mat,P0,P1,w,h,up=(0,0,1),ch=None,jit=0.,grain=0):
        """boxes from P0 to P1, w wide (across up), h high (along up); ch = broken edge"""
        P0=np.atleast_2d(np.asarray(P0,float)); P1=np.atleast_2d(np.asarray(P1,float)); n=max(len(P0),len(P1)); P0=np.broadcast_to(P0,(n,3)); P1=np.broadcast_to(P1,(n,3)); w=np.broadcast_to(np.asarray(w,float),(n,)).copy(); h=np.broadcast_to(np.asarray(h,float),(n,)).copy(); up=np.broadcast_to(np.asarray(up,float),(n,3)); L=np.linalg.norm(P1-P0,axis=1); T=un(P1-P0); sd=np.cross(T,up); bad=np.linalg.norm(sd,axis=1)<1e-4; sd[bad]=np.cross(T[bad],[0,1.,.01]); sd=un(sd); U=np.cross(sd,T); C=(P0+P1)/2; o=s.off(n); pid=s.r.random(n)
        if jit: C=C+s.r.normal(0,jit,(n,3)); w*=1+s.r.normal(0,.02,n); h*=1+s.r.normal(0,.02,n)
        ch=np.minimum(.006 if ch is None else ch,np.minimum(w,h)*.3); A=np.stack([T,sd,U],1); H=np.stack([L/2,w/2,h/2],1)          # axes as rows
        V=[];E=[];F=[];N=0; bev=s.lod<2 and ch.max()>0
        for ax in range(3):
            b,c=(ax+1)%3,(ax+2)%3
            for sg in(-1,1):
                q=np.zeros((n,4,3)); q[:,:,ax]=sg*H[:,ax,None]
                for k,(x,y) in enumerate(((-1,-1),(1,-1),(1,1),(-1,1))): q[:,k,b]=x*(H[:,b]-(ch if bev else 0)); q[:,k,c]=y*(H[:,c]-(ch if bev else 0))
                f=np.array([0,1,2,3] if sg>0 else [3,2,1,0]); V.append(q); E.append(np.zeros((n,4))); F.append(f+N); N+=4
        if bev:
            for ax in range(3):
                b,c=(ax+1)%3,(ax+2)%3
                for x in(-1,1):
                    for y in(-1,1):
                        q=np.zeros((n,4,3)); q[:,[0,1],ax]=-(H[:,ax]-ch)[:,None]; q[:,[2,3],ax]=(H[:,ax]-ch)[:,None]
                        for k,o_ in((0,0),(3,0),(1,1),(2,1)): q[:,k,b]=x*(H[:,b]-(0 if o_==0 else ch)); q[:,k,c]=y*(H[:,c]-(ch if o_==0 else 0))
                        f=np.array([0,1,2,3] if x*y<0 else [3,2,1,0]); V.append(q); E.append(np.ones((n,4))); F.append(f+N); N+=4
            for x in(-1,1):
                for y in(-1,1):
                    for z in(-1,1):
                        sg=np.array([x,y,z]); q=np.repeat((sg*H)[:,None],4,1); q[:,0]-=sg*np.stack([0*ch,ch,ch],1); q[:,1]-=sg*np.stack([ch,0*ch,ch],1); q[:,2]-=sg*np.stack([ch,ch,0*ch],1); q[:,3]=q[:,2]*.999+q[:,0]*.001; f=np.array([0,1,2,3] if x*y*z>0 else [3,2,1,0]); V.append(q); E.append(np.ones((n,4))); F.append(f+N); N+=4
        V=np.concatenate(V,1); E=np.concatenate(E,1); F=np.stack(F); X=C[:,None]+np.einsum("nki,nij->nkj",V,A); g=V+o[:,None]; 
        if grain==1: g=g[...,[1,0,2]]
        s.add(mat,X,(F[None]+np.arange(n)[:,None,None]*N),g,np.repeat(pid,N),E.ravel(),False)
    def beam(s,mat,a,b,w,h,**k): s.beams(mat,[a],[b],w,h,**k)
    # ------------------------------------------------ a plank bent along a line
    def sweep(s,mat,C,W,N,w,t,ch=.004,caps=True,pid=None,goff=None):
        """C (n,3) middle line, W (n,3) across, N (n,3) outwards, w (n) width, t thickness (out of C)"""
        C=np.asarray(C,float); n=len(C); w=np.broadcast_to(np.asarray(w,float),(n,)); t=np.broadcast_to(np.asarray(t,float),(n,)); sl=np.r_[0,np.cumsum(np.linalg.norm(np.diff(C,axis=0),axis=1))]; c=ch if s.lod<2 else 0
        if c: out=[(-1,0,0,0),(-1,0,1,-1),(-1,1,1,0),(1,-1,1,0),(1,0,1,-1),(1,0,0,0)]
        else: out=[(-1,0,0,0),(-1,0,1,0),(1,0,1,0),(1,0,0,0)]
        P=np.stack([C+W*(a*w/2+b*c)[:,None]+N*(d*t+e*c)[:,None] for a,b,d,e in out],1); U=np.stack([a*w/2+b*c for a,b,d,e in out],1); Z=np.stack([d*t+e*c for a,b,d,e in out],1); o=s.off(1)[0] if goff is None else goff; pid=s.r.random() if pid is None else pid; g=np.stack([np.repeat(sl[:,None],len(out),1),U,Z],-1)+o; V=[];G=[];F=[];E=[];k0=0
        for j in range(len(out)):
            j2=(j+1)%len(out); V+=[P[:,[j,j2]].reshape(-1,3)]; G+=[g[:,[j,j2]].reshape(-1,3)]; f=grid(n,2); F+=[f+k0]; k0+=2*n; E+=[np.full(2*n,1. if c and j in(1,3) else 0.)]
        fl=np.einsum("ij,ij->i",np.cross(W,np.gradient(C,axis=0)),N).mean()>0          # which way the sides run
        F=np.concatenate(F)
        if caps:
            for i,r in((0,0),(n-1,1)):
                q=[0,1,2,len(out)-1] if not c else None; cap=[(0,1,2,3)] if not c else [(0,1,4,5),(1,2,3,4)]; V+=[P[i]]; G+=[g[i]]; E+=[np.zeros(len(out))]; f=np.array(cap); F=np.concatenate([F,(f[:,::-1] if r==0 else f)+k0]); k0+=len(out)
        s.add(mat,np.concatenate(V),F if fl else F[:,::-1],np.concatenate(G),pid,np.concatenate(E),True)
    # ------------------------------------------------ round things
    def poles(s,mat,P0,P1,r0,r1=None,k=None,rings=2,wob=0.):
        P0=np.atleast_2d(np.asarray(P0,float)); P1=np.atleast_2d(np.asarray(P1,float)); n=max(len(P0),len(P1)); P0=np.broadcast_to(P0,(n,3)); P1=np.broadcast_to(P1,(n,3)); k=k or (14,10,6)[s.lod]; r0=np.broadcast_to(np.asarray(r0,float),(n,)); r1=r0 if r1 is None else np.broadcast_to(np.asarray(r1,float),(n,)); T=un(P1-P0); L=np.linalg.norm(P1-P0,axis=1); a=np.cross(T,np.where(np.abs(T[:,2:])<.9,[[0,0,1.]],[[1.,0,0]])); a=un(a); b=np.cross(T,a); f=np.arange(k)/k*2*np.pi; u=np.linspace(0,1,rings); C=P0[:,None]+(P1-P0)[:,None]*u[None,:,None]
        if wob: w_=s.r.normal(0,1,(n,2,3))*wob; C=C+(w_[:,:1]*np.sin(u*np.pi)[None,:,None]+w_[:,1:]*.5*np.sin(u*2*np.pi)[None,:,None])
        R=(r0[:,None]*(1-u)+r1[:,None]*u); X=C[:,:,None]+(a[:,None,None]*np.cos(f)[None,None,:,None]+b[:,None,None]*np.sin(f)[None,None,:,None])*R[:,:,None,None]; o=s.off(n); g=np.stack([np.broadcast_to((L[:,None]*u)[:,:,None],X.shape[:3]),np.broadcast_to(np.cos(f)[None,None]*R[...,None],X.shape[:3]),np.broadcast_to(np.sin(f)[None,None]*R[...,None],X.shape[:3])],-1)+o[:,None,None]; pid=s.r.random(n); F=grid(rings,k,True)[:,::-1]; m=rings*k; s.add(mat,X,(F[None]+np.arange(n)[:,None,None]*m),g,np.repeat(pid,m),0.,True)
        cap=np.array([(0,i,i+1,i+2) for i in range(1,k-2,2)]+([] if k%2==0 else [(0,k-2,k-1,k-1)])); cap=cap[[len(set(c))==4 for c in cap]]
        for i,r in((0,0),(rings-1,1)): s.add(mat,X[:,i],((cap if r else cap[:,::-1])[None]+np.arange(n)[:,None,None]*k),g[:,i][...,[1,0,2]],np.repeat(pid,k),0.,False)
    def pipe(s,mat,P,r,k=None,wrap=False,up=None,pid=None,edge=0.):
        P=np.asarray(P,float); n=len(P); k=k or (12,8,5)[s.lod]; T,a,b=frames(P,up,wrap); f=np.arange(k)/k*2*np.pi; R=np.broadcast_to(np.asarray(r,float).reshape(-1,1) if np.ndim(r)<2 else r,(n,k) if np.ndim(r)>1 else (n,1)); V=P[:,None]+(a[:,None]*np.cos(f)[None,:,None]+b[:,None]*np.sin(f)[None,:,None])*R[...,None]; sl=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]; g=np.stack([np.repeat(sl[:,None],k,1),np.repeat((f/2/np.pi)[None],n,0),np.zeros((n,k))],-1); F=grid(n,k,True)[:,::-1]
        if wrap: i=(n-1)*k+np.arange(k); j=np.arange(k); F=np.concatenate([F,np.stack([np.roll(i,-1),i,j,np.roll(j,-1)],1)])
        s.add(mat,V,F,g,s.r.random() if pid is None else pid,edge,True)
        if not wrap and k%2==0:
            cap=np.array([(0,i,i+1,i+2) for i in range(1,k-2,2)]); s.add(mat,V[0],cap[:,::-1],g[0],.5,0.,False); s.add(mat,V[-1],cap,g[-1],.5,0.,False)
    def rope(s,P,r,mat="rope",lay=None,strands=3,wrap=False):
        """three strands laid round one another near the camera, one cord with the twist in the material further off"""
        P=np.asarray(P,float)
        if s.lod>0 or strands==1: return s.pipe(mat+"1",P,r,wrap=wrap)
        L=np.linalg.norm(np.diff(P,axis=0),axis=1).sum(); lay=lay or r*7.; n=int(min(max(L/lay*9,12),2600)); sl=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]; q=np.linspace(0,L,n); C=np.stack([np.interp(q,sl,P[:,c]) for c in range(3)],1); T,a,b=frames(C); ph=q/lay*2*np.pi
        for j in range(strands): f=ph+j*2*np.pi/strands; s.pipe(mat,C+(a*np.cos(f)[:,None]+b*np.sin(f)[:,None])*r*.52,r*.52*(1+.03*np.sin(q*311+j)),k=7)
    def lathe(s,mat,prof,C=(0,0,0),ax=(0,0,1),n=None,wob=0.,M=None,smooth=True,edge=0.):
        """profile (radius,height) turned round ax through C"""
        p=np.array(prof,float); n=n or (56,28,14)[s.lod]; f=np.arange(n)/n*2*np.pi; V=np.stack([p[:,0][:,None]*np.cos(f),p[:,0][:,None]*np.sin(f),np.repeat(p[:,1][:,None],n,1)],-1); ax=un(np.array(ax,float)); x=un(np.cross(ax,[0,1.,0] if abs(ax[1])<.9 else [1.,0,0])); y=np.cross(ax,x); sl=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; g=np.stack([np.repeat((f*p[:,0].max())[None],len(p),0),np.repeat(sl[:,None],n,1),0*V[...,0]],-1)+s.off(1)[0]
        if wob: V[...,:2]*=1+wob*(np.sin(f*2+1)+.6*np.sin(f*5+2)+.4*np.sin(f*9))[None,:,None]
        s.add(mat,np.asarray(C)+V@np.stack([x,y,ax]),grid(len(p),n,True),g,s.r.random(),edge,smooth)
    def domes(s,mat,C,N,r,h=None,k=None):
        """nail heads: C (n,3), N (n,3)"""
        C=np.atleast_2d(np.asarray(C,float)); N=np.broadcast_to(np.asarray(N,float),C.shape); n=len(C)
        if n==0: return
        k=k or (8,6,4)[s.lod]; r=np.broadcast_to(np.asarray(r,float),(n,)); h=r*.5 if h is None else np.broadcast_to(h,(n,)); N=un(N); a=un(np.cross(N,np.where(np.abs(N[:,2:])<.9,[[0,0,1.]],[[1.,0,0]]))); b=np.cross(N,a); f=np.arange(k)/k*2*np.pi; pr=[(1.,-.25),(.92,.45),(.5,.9),(.02,1.)] if s.lod<1 else [(1.,-.2),(.7,.75),(.02,1.)]; X=np.stack([C[:,None]+(a[:,None]*np.cos(f)[None,:,None]+b[:,None]*np.sin(f)[None,:,None])*(r*q)[:,None,None]+N[:,None]*(h*z)[:,None,None] for q,z in pr],1); m=len(pr)*k; s.add(mat,X,grid(len(pr),k,True)[None]+np.arange(n)[:,None,None]*m,(X-C[:,None,None])+s.off(n)[:,None,None],np.repeat(s.r.random(n),m),0.,True)
    def sheet(s,mat,X,g=None,thick=0.,flip=False,pid=None):
        """a grid of points (n,m,3) as cloth, mat, hide; with thickness when asked"""
        X=np.asarray(X,float); n,m=X.shape[:2]; F=grid(n,m); F=F[:,::-1] if flip else F
        if g is None: u=np.r_[0,np.cumsum(np.linalg.norm(np.diff(X[:,m//2],axis=0),axis=1))]; v=np.r_[0,np.cumsum(np.linalg.norm(np.diff(X[n//2],axis=0),axis=1))]; g=np.stack([np.repeat(u[:,None],m,1),np.repeat(v[None],n,0),np.zeros((n,m))],-1)
        pid=s.r.random() if pid is None else pid
        if not thick: return s.add(mat,X,F,g,pid,0.,True)
        N=un(np.cross(np.gradient(X,axis=0),np.gradient(X,axis=1))); N=-N if flip else N; A=X+N*thick/2; B=X-N*thick/2; s.add(mat,A,F,g,pid,0.,True); s.add(mat,B,F[:,::-1],g,pid,0.,True); k=np.arange(n*m).reshape(n,m); r=np.r_[k[:,0],k[-1,1:],k[-2::-1,-1],k[0,-2:0:-1]]; r2=np.roll(r,-1); V=np.concatenate([A.reshape(-1,3)[r],B.reshape(-1,3)[r]]); i=np.arange(len(r)); j=np.roll(i,-1); f=np.stack([i,i+len(r),j+len(r),j],1); s.add(mat,V,f[:,::-1] if flip else f,np.tile(g.reshape(-1,3)[r],(2,1)),pid,1.,True)
    def make(s,name,M,coll=None,parent=None):
        """-> list of objects; M: function name -> Mat"""
        import bpy; from bk import mesh; R=[]
        for k,D in s.d.items():
            V=np.concatenate(D["V"]); F=np.concatenate(D["F"]); o=mesh(f"{name}.{k}",V,F,M(k),dict(g=np.concatenate(D["g"]),pid=np.concatenate(D["p"]),edge=np.concatenate(D["e"])),None,0,0,True,coll); sm=np.concatenate(D["s"])
            if len(o.data.polygons)==len(sm): o.data.polygons.foreach_set("use_smooth",sm)
            if parent is not None: o.parent=parent
            R.append(o)
        return R
    def faces(s): return sum(len(np.concatenate(D["F"])) for D in s.d.values())
def rot(x=0,y=0,z=0,t=(0,0,0),s=1.):
    """4x4: turns in degrees about x, then y, then z, then moves"""
    x,y,z=np.radians([x,y,z]); c,q=math.cos,math.sin; X=np.array([[1,0,0],[0,c(x),-q(x)],[0,q(x),c(x)]]); Y=np.array([[c(y),0,q(y)],[0,1,0],[-q(y),0,c(y)]]); Z=np.array([[c(z),-q(z),0],[q(z),c(z),0],[0,0,1]]); M=np.eye(4); M[:3,:3]=Z@Y@X*s; M[:3,3]=t; return M
