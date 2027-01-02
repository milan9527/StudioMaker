"""flu.py KIND OUT [frames] : fire as a fluid on the GPU (NVIDIA Warp). Staggered grid, MacCormack advection, warm-started red-black pressure, burning gas that cools.
writes OUT/fNNNN.npz : flame (uint8, full grid, cropped), smoke (uint8, half grid, cropped), and OUT/meta.npz : light[frames, lamps, (x,y,z,power,size)]"""
import sys,os,json,time,numpy as np,warp as wp; wp.config.quiet=True; wp.init(); D="cuda:0"; T0=time.time(); import fkinds
KIND,O=sys.argv[1:3]; C=fkinds.get(KIND); F=int(sys.argv[3]) if len(sys.argv)>3 else C["frames"]; os.makedirs(O,exist_ok=True); (x0,x1),(y0,y1),(z0,z1)=C["box"]; h=C["h"]; N=tuple(int(round((b-a)/h/8))*8 for a,b in C["box"]); org=wp.vec3(x0,y0,z0); nn=wp.vec3i(*N); print(KIND,"cells",N,round(np.prod(N)/1e6,1),"M",flush=True)
Z=lambda t=float:wp.zeros(N,dtype=t,device=D)
U,V,W=[[Z(),Z()] for _ in range(3)]; Q=[Z(wp.vec3) for _ in range(3)]; p=Z(); dv=Z(); om=Z(wp.vec3); sol=Z(wp.uint8); SRC=Z(wp.vec2)
@wp.func
def s1(a:wp.array3d(dtype=float),x:float,y:float,z:float,n:wp.vec3i):
    X=wp.clamp(x,0.0,float(n[0])-1.001); Y=wp.clamp(y,0.0,float(n[1])-1.001); E=wp.clamp(z,0.0,float(n[2])-1.001); i=int(X); j=int(Y); k=int(E); u=X-float(i); v=Y-float(j); s=E-float(k)
    return ((a[i,j,k]*(1.0-u)+a[i+1,j,k]*u)*(1.0-v)+(a[i,j+1,k]*(1.0-u)+a[i+1,j+1,k]*u)*v)*(1.0-s)+((a[i,j,k+1]*(1.0-u)+a[i+1,j,k+1]*u)*(1.0-v)+(a[i,j+1,k+1]*(1.0-u)+a[i+1,j+1,k+1]*u)*v)*s
@wp.func
def s3(a:wp.array3d(dtype=wp.vec3),x:float,y:float,z:float,n:wp.vec3i):
    X=wp.clamp(x,0.0,float(n[0])-1.001); Y=wp.clamp(y,0.0,float(n[1])-1.001); E=wp.clamp(z,0.0,float(n[2])-1.001); i=int(X); j=int(Y); k=int(E); u=X-float(i); v=Y-float(j); s=E-float(k)
    return ((a[i,j,k]*(1.0-u)+a[i+1,j,k]*u)*(1.0-v)+(a[i,j+1,k]*(1.0-u)+a[i+1,j+1,k]*u)*v)*(1.0-s)+((a[i,j,k+1]*(1.0-u)+a[i+1,j,k+1]*u)*(1.0-v)+(a[i,j+1,k+1]*(1.0-u)+a[i+1,j+1,k+1]*u)*v)*s
@wp.func
def vel(u:wp.array3d(dtype=float),v:wp.array3d(dtype=float),w:wp.array3d(dtype=float),q:wp.vec3,n:wp.vec3i):          # q in cells, centres at whole numbers ; result cells/s
    return wp.vec3(s1(u,q[0]+0.5,q[1],q[2],n),s1(v,q[0],q[1]+0.5,q[2],n),s1(w,q[0],q[1],q[2]+0.5,n))
@wp.func
def back(u:wp.array3d(dtype=float),v:wp.array3d(dtype=float),w:wp.array3d(dtype=float),q:wp.vec3,dt:float,n:wp.vec3i):
    a=vel(u,v,w,q,n); return q-vel(u,v,w,q-a*(0.5*dt),n)*dt
@wp.func
def mm1(a:wp.array3d(dtype=float),x:float,y:float,z:float,n:wp.vec3i,c:float):
    i=int(wp.clamp(x,0.0,float(n[0])-1.001)); j=int(wp.clamp(y,0.0,float(n[1])-1.001)); k=int(wp.clamp(z,0.0,float(n[2])-1.001)); lo=float(1e9); hi=float(-1e9)
    for d in range(8): e=a[i+(d&1),j+((d>>1)&1),k+((d>>2)&1)]; lo=wp.min(lo,e); hi=wp.max(hi,e)
    return wp.clamp(c,lo,hi)
@wp.kernel
def advvel(u:wp.array3d(dtype=float),v:wp.array3d(dtype=float),w:wp.array3d(dtype=float),u2:wp.array3d(dtype=float),v2:wp.array3d(dtype=float),w2:wp.array3d(dtype=float),n:wp.vec3i,dt:float):
    i,j,k=wp.tid(); a=float(i); b=float(j); c=float(k); q=wp.vec3(a-0.5,b,c); r=back(u,v,w,q,dt,n); f=s1(u,r[0]+0.5,r[1],r[2],n); g=r+vel(u,v,w,r,n)*dt; e=s1(u,g[0]+0.5,g[1],g[2],n); u2[i,j,k]=mm1(u,r[0]+0.5,r[1],r[2],n,f+0.5*(u[i,j,k]-e))
    q=wp.vec3(a,b-0.5,c); r=back(u,v,w,q,dt,n); f=s1(v,r[0],r[1]+0.5,r[2],n); g=r+vel(u,v,w,r,n)*dt; e=s1(v,g[0],g[1]+0.5,g[2],n); v2[i,j,k]=mm1(v,r[0],r[1]+0.5,r[2],n,f+0.5*(v[i,j,k]-e))
    q=wp.vec3(a,b,c-0.5); r=back(u,v,w,q,dt,n); f=s1(w,r[0],r[1],r[2]+0.5,n); g=r+vel(u,v,w,r,n)*dt; e=s1(w,g[0],g[1],g[2]+0.5,n); w2[i,j,k]=mm1(w,r[0],r[1],r[2]+0.5,n,f+0.5*(w[i,j,k]-e))
@wp.kernel
def advq(u:wp.array3d(dtype=float),v:wp.array3d(dtype=float),w:wp.array3d(dtype=float),a:wp.array3d(dtype=wp.vec3),b:wp.array3d(dtype=wp.vec3),n:wp.vec3i,dt:float):
    i,j,k=wp.tid(); q=wp.vec3(float(i),float(j),float(k)); r=back(u,v,w,q,dt,n); b[i,j,k]=s3(a,r[0],r[1],r[2],n)
@wp.kernel
def corrq(u:wp.array3d(dtype=float),v:wp.array3d(dtype=float),w:wp.array3d(dtype=float),a:wp.array3d(dtype=wp.vec3),b:wp.array3d(dtype=wp.vec3),o:wp.array3d(dtype=wp.vec3),n:wp.vec3i,dt:float):
    i,j,k=wp.tid(); q=wp.vec3(float(i),float(j),float(k)); r=back(u,v,w,q,dt,n); g=q+(q-r); e=s3(b,g[0],g[1],g[2],n); c=b[i,j,k]+(a[i,j,k]-e)*0.5
    x=int(wp.clamp(r[0],0.0,float(n[0])-1.001)); y=int(wp.clamp(r[1],0.0,float(n[1])-1.001)); z=int(wp.clamp(r[2],0.0,float(n[2])-1.001)); lo=wp.vec3(1e9,1e9,1e9); hi=wp.vec3(-1e9,-1e9,-1e9)
    for d in range(8): f=a[x+(d&1),y+((d>>1)&1),z+((d>>2)&1)]; lo=wp.min(lo,f); hi=wp.max(hi,f)
    o[i,j,k]=wp.vec3(wp.clamp(c[0],lo[0],hi[0]),wp.clamp(c[1],lo[1],hi[1]),wp.clamp(c[2],lo[2],hi[2]))
@wp.struct
class Pm:
    h:float; dt:float; t:float; life:float; cool:float; buoy:float; heavy:float; soot:float; fade:float; turb:float; tf:float; thr:float; nf:float; nr:float; wind:wp.vec3; gust:float; push:float; z0:float; sc:float; lam:float
@wp.func
def nz(s:int,q:wp.vec3): return wp.noise(wp.uint32(s),q)
@wp.kernel
def burn(a:wp.array3d(dtype=wp.vec3),src:wp.array3d(dtype=wp.vec2),dv:wp.array3d(dtype=float),P:Pm,o:wp.vec3,seed:int):          # src: strength, moment of catching fire
    i,j,k=wp.tid(); q=o+wp.vec3(float(i)+0.5,float(j)+0.5,float(k)+0.5)*P.h; c=a[i,j,k]; f=c[0]; T=c[1]; s=c[2]; e=0.0; m=src[i,j,k]
    n1=nz(seed+1,q*P.nf*0.5+wp.vec3(0.0,0.0,-P.t*P.nr*0.4)); lf=P.life*(1.0+0.5*n1); f0=f; f=wp.max(f-P.dt/lf,0.0); T=wp.max(wp.max(T-P.dt*P.cool*(0.25+T*T),0.0),f*0.0+wp.smoothstep(0.0,0.35,f)*0.95*wp.where(f0>0.0,1.0,0.0))
    s=s*wp.exp(-P.dt*P.fade)+P.soot*P.dt*wp.smoothstep(0.0,0.08,f0)*(1.0-wp.smoothstep(0.10,0.55,f0))
    if m[0]>0.0 and P.t>m[1]:
        g=nz(seed,q*P.nf+wp.vec3(0.0,0.0,-P.t*P.nr))+0.5*nz(seed+4,q*(P.nf*2.3)+wp.vec3(0.0,0.0,-P.t*P.nr*2.1)); up=wp.smoothstep(0.0,0.6,P.t-m[1]); a_=m[0]*up*wp.smoothstep(P.thr,P.thr+0.35,g)
        if P.lam>0.0: s=wp.max(s,P.lam*wp.min(a_,1.0)); T=wp.max(T,0.5*a_); e=P.push*a_
        elif a_>0.02: f=wp.max(f,0.55*a_+0.45*wp.min(a_*1.3,1.0)); T=wp.max(T,0.9*a_); e=P.push*a_; s=s+P.soot*P.dt*0.35*a_
    a[i,j,k]=wp.vec3(f,T,wp.min(s,3.0)); dv[i,j,k]=e
@wp.kernel
def curl(u:wp.array3d(dtype=float),v:wp.array3d(dtype=float),w:wp.array3d(dtype=float),om:wp.array3d(dtype=wp.vec3),n:wp.vec3i):
    i,j,k=wp.tid(); a=wp.max(i-1,0); b=wp.min(i+1,n[0]-1); c=wp.max(j-1,0); d=wp.min(j+1,n[1]-1); e=wp.max(k-1,0); f=wp.min(k+1,n[2]-1); om[i,j,k]=wp.vec3((w[i,d,k]-w[i,c,k])-(v[i,j,f]-v[i,j,e]),(u[i,j,f]-u[i,j,e])-(w[b,j,k]-w[a,j,k]),(v[b,j,k]-v[a,j,k])-(u[i,d,k]-u[i,c,k]))*0.5
@wp.func
def fconf(om:wp.array3d(dtype=wp.vec3),i:int,j:int,k:int,n:wp.vec3i):
    a=wp.max(i-1,0); b=wp.min(i+1,n[0]-1); c=wp.max(j-1,0); d=wp.min(j+1,n[1]-1); e=wp.max(k-1,0); f=wp.min(k+1,n[2]-1); g=wp.vec3(wp.length(om[b,j,k])-wp.length(om[a,j,k]),wp.length(om[i,d,k])-wp.length(om[i,c,k]),wp.length(om[i,j,f])-wp.length(om[i,j,e])); l=wp.length(g)+1e-5; return wp.cross(g/l,om[i,j,k])
@wp.kernel
def force(u:wp.array3d(dtype=float),v:wp.array3d(dtype=float),w:wp.array3d(dtype=float),a:wp.array3d(dtype=wp.vec3),om:wp.array3d(dtype=wp.vec3),P:Pm,o:wp.vec3,n:wp.vec3i,conf:float,seed:int):
    i,j,k=wp.tid(); q=o+wp.vec3(float(i)+0.5,float(j)+0.5,float(k)+0.5)*P.h; c=a[i,j,k]; cz=a[i,j,wp.max(k-1,0)]; cf=fconf(om,i,j,k,n)*(conf*P.dt)*(0.15+wp.min(c[1]+c[2]*0.3,1.0)); ih=1.0/P.h
    b=q*P.tf+wp.vec3(0.0,0.0,-P.t*P.nr*0.5); d=q*(P.tf*2.7)+wp.vec3(3.0,1.0,-P.t*P.nr*1.1); tk=P.turb*P.dt*(0.05+wp.min(c[1]*1.2+c[2]*0.3,1.2))*ih; tx=(nz(seed+20,b)+0.7*nz(seed+23,d))*tk; ty=(nz(seed+21,b)+0.7*nz(seed+24,d))*tk; tz=(nz(seed+22,b)+0.7*nz(seed+25,d))*tk*0.7
    ed=wp.min(wp.min(wp.min(float(i),float(n[0]-1-i)),wp.min(float(j),float(n[1]-1-j))),float(n[2]-1-k)); rl=P.dt*(0.06+6.0*(1.0-wp.smoothstep(0.0,8.0,ed))); gu=1.0+P.gust*nz(seed+40,wp.vec3(q[0]*0.12/P.sc-P.t*0.5,q[1]*0.12/P.sc,P.t*0.35)); gy=P.gust*nz(seed+41,wp.vec3(q[0]*0.12/P.sc-P.t*0.5,q[1]*0.12/P.sc,P.t*0.35))*wp.length(P.wind); pr=0.55+0.45*wp.smoothstep(0.0,1.0,(q[2]-P.z0)/(3.0*P.sc))
    wx=(P.wind[0]*gu-P.wind[1]*gy/(wp.length(P.wind)+1e-3))*pr*ih; wy=(P.wind[1]*gu+P.wind[0]*gy/(wp.length(P.wind)+1e-3))*pr*ih
    u[i,j,k]=u[i,j,k]+cf[0]+tx+(wx-u[i,j,k])*rl; v[i,j,k]=v[i,j,k]+cf[1]+ty+(wy-v[i,j,k])*rl
    T=0.5*(c[1]+cz[1]); s=0.5*(c[2]+cz[2]); w[i,j,k]=w[i,j,k]*(1.0-rl*0.3)+cf[2]+tz+P.dt*ih*(P.buoy*T-P.heavy*s)
@wp.kernel
def bound(u:wp.array3d(dtype=float),v:wp.array3d(dtype=float),w:wp.array3d(dtype=float),sol:wp.array3d(dtype=wp.uint8)):
    i,j,k=wp.tid(); m=sol[i,j,k]>wp.uint8(0)
    if m or (i>0 and sol[wp.max(i-1,0),j,k]>wp.uint8(0)): u[i,j,k]=0.0
    if m or (j>0 and sol[i,wp.max(j-1,0),k]>wp.uint8(0)): v[i,j,k]=0.0
    if m or k==0 or sol[i,j,wp.max(k-1,0)]>wp.uint8(0): w[i,j,k]=0.0
@wp.kernel
def div(u:wp.array3d(dtype=float),v:wp.array3d(dtype=float),w:wp.array3d(dtype=float),e:wp.array3d(dtype=float),n:wp.vec3i):
    i,j,k=wp.tid(); a=wp.where(i<n[0]-1,u[wp.min(i+1,n[0]-1),j,k],u[i,j,k]); b=wp.where(j<n[1]-1,v[i,wp.min(j+1,n[1]-1),k],v[i,j,k]); c=wp.where(k<n[2]-1,w[i,j,wp.min(k+1,n[2]-1)],w[i,j,k]); e[i,j,k]=a-u[i,j,k]+b-v[i,j,k]+c-w[i,j,k]-e[i,j,k]
@wp.func
def nb(p:wp.array3d(dtype=float),s:wp.array3d(dtype=wp.uint8),i:int,j:int,k:int,n:wp.vec3i,own:float):
    if i<0 or j<0 or i>=n[0] or j>=n[1] or k>=n[2]: return 0.0
    if k<0: return own
    if s[i,j,k]>wp.uint8(0): return own
    return p[i,j,k]
@wp.kernel
def sor(p:wp.array3d(dtype=float),e:wp.array3d(dtype=float),s:wp.array3d(dtype=wp.uint8),n:wp.vec3i,par:int,wr:float):
    i,j,k_=wp.tid(); k=2*k_+((i+j+par)&1)
    if k>=n[2]: return
    if s[i,j,k]>wp.uint8(0): return
    c=p[i,j,k]; g=(nb(p,s,i-1,j,k,n,c)+nb(p,s,i+1,j,k,n,c)+nb(p,s,i,j-1,k,n,c)+nb(p,s,i,j+1,k,n,c)+nb(p,s,i,j,k-1,n,c)+nb(p,s,i,j,k+1,n,c)-e[i,j,k])/6.0; p[i,j,k]=c+(g-c)*wr
@wp.kernel
def proj(u:wp.array3d(dtype=float),v:wp.array3d(dtype=float),w:wp.array3d(dtype=float),p:wp.array3d(dtype=float),s:wp.array3d(dtype=wp.uint8),n:wp.vec3i):
    i,j,k=wp.tid(); c=p[i,j,k]; u[i,j,k]=u[i,j,k]-(c-nb(p,s,i-1,j,k,n,c)); v[i,j,k]=v[i,j,k]-(c-nb(p,s,i,j-1,k,n,c)); w[i,j,k]=w[i,j,k]-(c-nb(p,s,i,j,k-1,n,c))
@wp.func
def edge(i:int,j:int,k:int,n:wp.vec3i,w:float):          # smoke thins out before the walls of the box
    x=wp.min(float(i),float(n[0]-1-i))/(w*float(n[0])); y=wp.min(float(j),float(n[1]-1-j))/(w*float(n[1])); z=float(n[2]-1-k)/(w*1.5*float(n[2])); return wp.smoothstep(0.0,1.0,x)*wp.smoothstep(0.0,1.0,y)*wp.smoothstep(0.0,1.0,z)
@wp.kernel
def out1(a:wp.array3d(dtype=wp.vec3),f:wp.array3d(dtype=wp.uint8)): i,j,k=wp.tid(); c=a[i,j,k]; f[i,j,k]=wp.uint8(wp.clamp(c[0],0.0,1.0)*255.0)
@wp.kernel
def out1s(a:wp.array3d(dtype=wp.vec3),f:wp.array3d(dtype=wp.uint8),n:wp.vec3i): i,j,k=wp.tid(); f[i,j,k]=wp.uint8(wp.sqrt(wp.clamp(a[i,j,k][2]*edge(i,j,k,n,0.16),0.0,1.0))*252.0)
@wp.kernel
def out2(a:wp.array3d(dtype=wp.vec3),f:wp.array3d(dtype=wp.uint8),n:wp.vec3i):
    i,j,k=wp.tid(); m=float(0.0)
    for d in range(8): m=m+a[2*i+(d&1),2*j+((d>>1)&1),2*k+((d>>2)&1)][2]
    f[i,j,k]=wp.uint8(wp.sqrt(wp.clamp(m/16.0*edge(2*i,2*j,2*k,n,0.12),0.0,1.0))*255.0)          # m/8 is 0..2
ax=[a+(np.arange(n)+.5)*h for a,n in zip((x0,y0,z0),N)]; G=np.meshgrid(*ax,indexing="ij",sparse=True)
def setmask(t):
    m,a,s=C["mask"](*G,t); SRC.assign(np.stack([np.broadcast_to(m,N).astype(np.float32),np.broadcast_to(a,N).astype(np.float32)],-1)); sol.assign(np.broadcast_to(s,N).astype(np.uint8))
setmask(-9.)
P=Pm(); sub=C.get("sub",3); P.h=h; P.dt=1/24/sub; 
for k,d in dict(life=1.,cool=.8,buoy=15.,heavy=.6,soot=.8,fade=.25,turb=6.,tf=.5,thr=-.1,nf=.8,nr=1.2,gust=.35,push=1.2,lam=0.).items(): setattr(P,k,float(C.get(k,d)))
P.z0=z0; P.sc=C.get("sc",1.); P.wind=wp.vec3(*[float(a) for a in C["wind"]]); [a.fill_(float(w/h)) for a,w in((U[0],C["wind"][0]*.8),(V[0],C["wind"][1]*.8))]
fl=Z(wp.uint8); hN=tuple(a//2 for a in N); sm=wp.zeros(hN,dtype=wp.uint8,device=D); pre=C.get("pre",48); L=[]; nl=C.get("lamps",3); seed=C.get("seed",1)*100; size=0
def crop(a,pad=2):
    a=np.minimum(a,252); o=[]
    for ax_ in range(3): k=np.flatnonzero(a.max(tuple(i for i in range(3) if i!=ax_))>3); o.append((max(int(k[0])-pad,0),min(int(k[-1])+pad+1,a.shape[ax_])) if len(k) else (0,2))
    return a[tuple(slice(*q) for q in o)],np.array([q[0] for q in o])
for i in range(-pre,F):
    if C.get("moving"): setmask(i/24)
    if "windf" in C: P.wind=wp.vec3(*[float(a) for a in C["windf"](i/24)])
    for s_ in range(sub):
        P.t=(i+s_/sub)/24.; wp.launch(advvel,N,inputs=[U[0],V[0],W[0],U[1],V[1],W[1],nn,P.dt],device=D); wp.launch(advq,N,inputs=[U[0],V[0],W[0],Q[0],Q[1],nn,P.dt],device=D); wp.launch(corrq,N,inputs=[U[0],V[0],W[0],Q[0],Q[1],Q[2],nn,P.dt],device=D); Q[0],Q[2]=Q[2],Q[0]; U.reverse(); V.reverse(); W.reverse()
        wp.launch(burn,N,inputs=[Q[0],SRC,dv,P,org,seed],device=D); wp.launch(curl,N,inputs=[U[0],V[0],W[0],om,nn],device=D); wp.launch(force,N,inputs=[U[0],V[0],W[0],Q[0],om,P,org,nn,C.get("conf",2.),seed],device=D); wp.launch(bound,N,inputs=[U[0],V[0],W[0],sol],device=D); wp.launch(div,N,inputs=[U[0],V[0],W[0],dv,nn],device=D)
        for it in range(C.get("iters",36)):
            for r in(0,1): wp.launch(sor,(N[0],N[1],N[2]//2),inputs=[p,dv,sol,nn,r,1.75],device=D)
        wp.launch(proj,N,inputs=[U[0],V[0],W[0],p,sol,nn],device=D); wp.launch(bound,N,inputs=[U[0],V[0],W[0],sol],device=D)
    if i>=0:
        wp.launch(out1s if C.get('lam') else out1,N,inputs=[Q[0],fl]+([nn] if C.get('lam') else []),device=D); wp.launch(out2,hN,inputs=[Q[0],sm,nn],device=D); a=fl.numpy(); b=sm.numpy(); q=a[::2,::2,::2].astype(np.float32)/255; e=np.clip((q-.05)/.5,0,1)*q; w=e.sum((1,2)); cw=np.cumsum(w)/max(w.sum(),1e-6); R=[]
        for l in range(nl):
            lo,hi=np.searchsorted(cw,l/nl),max(np.searchsorted(cw,(l+1)/nl),np.searchsorted(cw,l/nl)+1); g=e[lo:hi]; s=g.sum()+1e-9; cx,cy,cz=[float((g.sum(tuple(u for u in range(3) if u!=d))*np.arange(g.shape[d])).sum()/s) for d in range(3)]; sz=float(np.sqrt((g.sum((0,1))*(np.arange(g.shape[2])-cz)**2).sum()/s)); R.append([x0+(lo+cx+.5)*2*h,y0+(cy+.5)*2*h,z0+(cz+.5)*2*h,float(s)*(2*h)**3,sz*2*h])
        L.append(R); A,oa=crop(a); B_,ob=crop(b); np.savez_compressed(f"{O}/f{i:04d}.npz",f=(A+2)//5,fo=oa,s=(B_+1)//3,so=ob); size+=os.path.getsize(f"{O}/f{i:04d}.npz")
    if i%24==0: print(i,"T",round(time.time()-T0),"wmax m/s",round(float(np.abs(W[0].numpy()).max())*h,1),"flame m3",round(float(np.sum([r[3] for r in L[-1]])),2) if L else "","MB",round(size/1e6),flush=True)
np.savez(f"{O}/meta.npz",light=np.array(L),h=h,o=np.array([x0,y0,z0]),N=np.array(N),kind=KIND); print("FLUDONE",KIND,round(time.time()-T0),"s",round(size/1e6),"MB",flush=True)
