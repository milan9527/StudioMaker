"""clo.py KIND OUT : flags in the wind on the GPU (Warp, XPBD). Local frame: pole along z at the origin (streamer: hangs from a bar along y at z=0), the wind blows to +x.
writes OUT/KIND_STATE_P.npz : x uint16 [frames,nu,nv,3], lo, hi ; states still, breeze, strong, turn (calm -> strong)"""
import sys,os,time,numpy as np,warp as wp; wp.config.quiet=True; wp.init(); D="cuda:0"; T0=time.time(); KIND,O=sys.argv[1:3]; os.makedirs(O,exist_ok=True)
G=dict(banner=dict(W=1.55,H=3.1,nu=63,nv=125),tri=dict(W=2.5,H=1.6,nu=101,nv=65),streamer=dict(W=.44,H=4.2,nu=19,nv=169),altar=dict(W=.72,H=.50,nu=37,nv=26))[KIND]; W,H,nu,nv=G["W"],G["H"],G["nu"],G["nv"]; PH=6; ST=["still","breeze","strong","turn"]; B=PH*len(ST); F=264
u,v=np.meshgrid(np.linspace(0,1,nu),np.linspace(0,1,nv),indexing="ij")
if KIND=="streamer": R=np.stack([0*u,(u-.5)*W,-v*H],-1); pin=v<1e-6
elif KIND=="tri": R=np.stack([.02+u*W,0*u,-H*.5+(.5-v)*H*(1-.95*u)-.0*u],-1); pin=(u<1e-6)&(np.arange(nv)[None]%8==0)
else: R=np.stack([.02+u*W,0*u,-v*H],-1); pin=(u<1e-6)&(np.arange(nv)[None]%(8 if KIND=="banner" else 5)==0)
r0=.0 if KIND=="streamer" else .019; m0=.16; S=(B,nu,nv); X0=np.repeat(R[None],B,0).astype(np.float32); rng=np.random.default_rng(4)
st=np.repeat(np.arange(4),PH); sg=np.where((st==0)|(st==3),-1.,1.)
if KIND!="streamer": X0[...,0]*=sg[:,None,None]
X0[...,1]+=(np.sin(u*9+rng.uniform(0,6,(B,1,1)))*.02*u).astype(np.float32); x=wp.array(X0,dtype=wp.vec3,device=D); xp=wp.clone(x); vv=wp.zeros(S,dtype=wp.vec3,device=D); w=wp.array(np.repeat((~pin)[None]*1.,B,0).astype(np.float32),dtype=float,device=D); WD=wp.zeros((B,3),dtype=float,device=D); SD=wp.array(np.arange(B)*17+3,dtype=int,device=D); rest=wp.array(R.astype(np.float32),dtype=wp.vec3,device=D)
ar=W*H/(nu-1)/(nv-1)*(.52 if KIND=="tri" else 1.)
@wp.kernel
def pred(x:wp.array3d(dtype=wp.vec3),xp:wp.array3d(dtype=wp.vec3),v:wp.array3d(dtype=wp.vec3),w:wp.array3d(dtype=float),wd:wp.array2d(dtype=float),sd:wp.array(dtype=int),t:float,dt:float,ar:float,m0:float,nu:int,nv:int,su:float):
    b,i,j=wp.tid(); p=x[b,i,j]; xp[b,i,j]=p
    if w[b,i,j]==0.0: return
    a=x[b,wp.min(i+1,nu-1),j]-x[b,wp.max(i-1,0),j]; c=x[b,i,wp.min(j+1,nv-1)]-x[b,i,wp.max(j-1,0)]; n=wp.cross(a,c); l=wp.length(n)+1e-9; n=n/l; A=l*wp.where(i==0 or i==nu-1,0.5,0.25)*wp.where(j==0 or j==nv-1,2.0,1.0); U=wd[b,0]; s=wp.uint32(sd[b]); aU=wp.abs(U)
    q=wp.vec3(p[0]-wd[b,2]*0.75,p[1],p[2]); q2=q*1.1; q3=q*2.7; k=0.10+0.26*aU+wd[b,1]
    tu=wp.vec3(wp.noise(s,q2)*0.8,wp.noise(s+wp.uint32(1),q2)*1.25,wp.noise(s+wp.uint32(2),q2)*0.5)+wp.vec3(wp.noise(s+wp.uint32(3),q3),wp.noise(s+wp.uint32(4),q3)*1.2,wp.noise(s+wp.uint32(5),q3)*0.6)*0.55
    fu=float(i)/float(nu-1)
    if su<0.5: fu=float(j)/float(nv-1)
    fl=aU*(0.45+1.5*fu)*(wp.noise(s+wp.uint32(11),wp.vec3((p[0]-wd[b,2]*0.55)*1.7,p[2]*0.45,t*0.25))*1.5+0.45*wp.noise(s+wp.uint32(12),wp.vec3((p[0]-wd[b,2]*0.6)*4.2,p[2]*1.3,t*0.5)))
    tu=tu+wp.vec3(0.0,fl/k,0.0); gu=1.0+0.30*wp.noise(s+wp.uint32(7),wp.vec2(t*0.45,0.5)); gy=aU*0.28*wp.noise(s+wp.uint32(8),wp.vec2(t*0.35,3.5)); vr=wp.vec3(U*gu,gy,aU*0.03)+tu*k-v[b,i,j]; vn=wp.dot(vr,n); sp=wp.length(vr)
    f=n*(0.5*1.2*A*1.9*vn*sp)+(vr-n*vn)*(0.5*1.2*A*0.07*sp); ac=f/(m0*ar)+wp.vec3(0.0,0.0,-9.81); al=wp.length(ac)
    if al>900.0: ac=ac*(900.0/al)
    v2=(v[b,i,j]+ac*dt)*wp.exp(-dt*0.25); x[b,i,j]=p+v2*dt
@wp.kernel
def link(x:wp.array3d(dtype=wp.vec3),w:wp.array3d(dtype=float),R:wp.array2d(dtype=wp.vec3),di:int,dj:int,ax:int,md:int,lo:int,nu:int,nv:int,al:float):
    b,i,j=wp.tid(); k=wp.where(ax==0,i,j)
    if k%md<lo or k%md>=lo+md/2: return
    i2=i+di; j2=j+dj
    if i2<0 or j2<0 or i2>=nu or j2>=nv: return
    L=wp.length(R[i2,j2]-R[i,j]); d=x[b,i2,j2]-x[b,i,j]; l=wp.length(d)+1e-9; wa=w[b,i,j]; wb=w[b,i2,j2]; s=wa+wb
    if s==0.0: return
    c=(l-L)/(s+al); g=d*(c/l); x[b,i,j]=x[b,i,j]+g*wa; x[b,i2,j2]=x[b,i2,j2]-g*wb
@wp.kernel
def post(x:wp.array3d(dtype=wp.vec3),xp:wp.array3d(dtype=wp.vec3),v:wp.array3d(dtype=wp.vec3),w:wp.array3d(dtype=float),dt:float,r0:float):
    b,i,j=wp.tid()
    if w[b,i,j]==0.0: return
    p=x[b,i,j]; r=wp.sqrt(p[0]*p[0]+p[1]*p[1])
    if r0>0.0 and r<r0 and i>0: p=wp.vec3(p[0]*r0/(r+1e-6),p[1]*r0/(r+1e-6),p[2]); x[b,i,j]=p
    v[b,i,j]=(p-xp[b,i,j])/dt
@wp.kernel
def damp(v:wp.array3d(dtype=wp.vec3),o:wp.array3d(dtype=wp.vec3),nu:int,nv:int,k:float):
    b,i,j=wp.tid(); m=(v[b,wp.min(i+1,nu-1),j]+v[b,wp.max(i-1,0),j]+v[b,i,wp.min(j+1,nv-1)]+v[b,i,wp.max(j-1,0)])*0.25; o[b,i,j]=v[b,i,j]+(m-v[b,i,j])*k
SUB=32; dt=1/24/SUB; vo=wp.zeros(S,dtype=wp.vec3,device=D); phs=np.tile(np.arange(PH),4); START=1.0+.12*phs; pre=150; out=[]; adv=np.zeros(B)
def wind(t):
    s=lambda a:np.clip(a,0,1)**2*(3-2*np.clip(a,0,1)); U=np.zeros(B); ex=np.zeros(B); U[st==0]=.25; U[st==1]=3.0; U[st==2]=7.5; r=s((t-START)/2.0); tu=st==3; U[tu]=(-.35+(7.2+.35)*r**1.3)[tu]; ex[tu]=(.5*s((t-START+.5)/.8)*(1-r))[tu]; ex[st==0]=.12; return U,ex
LK=[(1,0,0,2,0,0.),(1,0,0,2,1,0.),(0,1,1,2,0,0.),(0,1,1,2,1,0.),(1,1,0,2,0,.6),(1,1,0,2,1,.6),(1,-1,0,2,0,.6),(1,-1,0,2,1,.6),(2,0,0,4,0,60.),(2,0,0,4,2,60.),(0,2,1,4,0,60.),(0,2,1,4,2,60.)]
for i in range(-pre,F):
    for s_ in range(SUB):
        t=(i+s_/SUB)/24; U,ex=wind(t); adv+=np.abs(U)*dt+.2*dt; 
        if s_%4==0: WD.assign(np.stack([U,ex,adv],1).astype(np.float32))
        wp.launch(pred,S,inputs=[x,xp,vv,w,WD,SD,t+20.,dt,ar,m0,nu,nv,0. if KIND=='streamer' else 1.],device=D)
        for it in range(2):
            for di,dj,ax,md,lo,al in LK: wp.launch(link,S,inputs=[x,w,rest,di,dj,ax,md,lo,nu,nv,al],device=D)
        wp.launch(post,S,inputs=[x,xp,vv,w,dt,r0],device=D); wp.launch(damp,S,inputs=[vv,vo,nu,nv,.035],device=D); vv,vo=vo,vv
    if i>=0: q=x.numpy(); out.append(q if KIND=="altar" else q[:,::2,::2])
    if i%60==0: q=x.numpy(); print(KIND,i,round(time.time()-T0),"reach x by state",[round(float(q[st==k][:,-1 if KIND!="streamer" else slice(None),:,0].mean()),2) for k in range(4)],flush=True)
A=np.stack(out,1); print("finite",np.isfinite(A).all())
for b in range(B): a=A[b]; lo,hi=a.min((0,1,2)),a.max((0,1,2)); np.savez_compressed(f"{O}/{KIND}_{ST[st[b]]}_{phs[b]}.npz",x=((a-lo)/(hi-lo+1e-9)*65535+.5).astype(np.uint16),lo=lo,hi=hi)
print("CLODONE",KIND,round(time.time()-T0),"s",round(sum(os.path.getsize(f"{O}/{f}") for f in os.listdir(O) if f.startswith(KIND))/1e6),"MB")
