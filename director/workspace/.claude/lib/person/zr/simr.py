"""simr.py ACT OUT : the robe below the belt on the walking legs, inside the skirt of plates (Warp, XPBD) -> OUT.npz skirt (frames, points, 3)"""
import sys,time,numpy as np,warp as wp; wp.init(); D="cuda:0"; Z=np.load('d/cut.npz'); A3=lambda a:wp.array(np.asarray(a,np.float32),dtype=wp.vec3,device=D)
def colour(I,n):
    col=np.zeros(len(I),np.int32); last=np.zeros(n,np.int64)
    for i,(a,b) in enumerate(I.tolist()):
        u=int(last[a])|int(last[b]); c=0
        while u>>c&1: c+=1
        col[i]=c; last[a]|=1<<c; last[b]|=1<<c
    return col
def sets(I,r0,r1,k,n): c=colour(I,n); o=np.argsort(c,kind="stable"); c=c[o]; st=np.r_[0,np.flatnonzero(np.diff(c))+1,len(c)]; return wp.array(I[o].astype(np.int32),dtype=wp.vec2i,device=D),wp.array(r0[o].astype(np.float32),device=D),wp.array(r1[o].astype(np.float32),device=D),float(k),[(int(a),int(b)) for a,b in zip(st,st[1:])]
@wp.kernel
def predict(x:wp.array(dtype=wp.vec3),v:wp.array(dtype=wp.vec3),p:wp.array(dtype=wp.vec3),w:wp.array(dtype=float),h:float,g:float,damp:float):
    i=wp.tid()
    if w[i]>0.0:
        u=(v[i]+wp.vec3(0.0,0.0,-g*h))*damp; s=wp.length(u)
        if s>4.0: u=u*(4.0/s)
        p[i]=x[i]+u*h
    else: p[i]=x[i]
@wp.kernel
def dist(p:wp.array(dtype=wp.vec3),w:wp.array(dtype=float),I:wp.array(dtype=wp.vec2i),A:wp.array(dtype=float),B:wp.array(dtype=float),t:float,k:float,off:int):
    j=wp.tid()+off; a=I[j][0]; b=I[j][1]; s=w[a]+w[b]
    if s>0.0:
        d=p[a]-p[b]; l=wp.length(d); c=l-(A[j]*(1.0-t)+B[j]*t)
        if l>1e-9: q=d*(c/(l*(s+k))); p[a]=p[a]-q*w[a]; p[b]=p[b]+q*w[b]
@wp.kernel
def body(p:wp.array(dtype=wp.vec3),x:wp.array(dtype=wp.vec3),w:wp.array(dtype=float),m:wp.uint64,th:float,mu:float):
    i=wp.tid()
    if w[i]>0.0:
        q=wp.mesh_query_point_sign_normal(m,p[i],0.05)
        if q.result:
            c=wp.mesh_eval_position(m,q.face,q.u,q.v); d=p[i]-c; l=wp.length(d); s=l*q.sign
            if l>1e-7 and s<th: n=d/l*q.sign; p[i]=p[i]+n*(th-s); e=p[i]-x[i]; e=e-n*wp.dot(e,n); p[i]=p[i]-e*mu
@wp.kernel
def held(p:wp.array(dtype=wp.vec3),x:wp.array(dtype=wp.vec3),w:wp.array(dtype=float),m:wp.uint64,mu:float,sl:wp.array(dtype=float),ntr:int):
    i=wp.tid()
    if w[i]>0.0:
        q=wp.mesh_query_point_no_sign(m,p[i],0.045)
        if q.result:
            c=wp.mesh_eval_position(m,q.face,q.u,q.v); n=wp.mesh_eval_face_normal(m,q.face); d=p[i]-c; s=wp.dot(d,n)
            if sl[i]>0.45 and q.face<ntr:          # a sleeve stays outside the cuirass
                if s<0.011 and s>-0.030: p[i]=p[i]+n*wp.min(0.011-s,0.004)
            elif s>0.0 and wp.length(d-n*s)<0.003: p[i]=p[i]-n*wp.min(s,0.005); e=p[i]-x[i]; e=e-n*wp.dot(e,n); p[i]=p[i]-e*mu
@wp.kernel
def selfhit(gr:wp.uint64,p:wp.array(dtype=wp.vec3),x0:wp.array(dtype=wp.vec3),w:wp.array(dtype=float),d:wp.array(dtype=wp.vec3),r:float):
    i=wp.hash_grid_point_id(gr,wp.tid()); d[i]=wp.vec3(0.0,0.0,0.0)
    if w[i]>0.0:
        a=wp.vec3(0.0,0.0,0.0); c=float(0.0)
        for j in wp.hash_grid_query(gr,p[i],r):
            if j!=i:
                e=p[i]-p[j]; l=wp.length(e)
                if l<r and l>1e-7:
                    if wp.length(x0[i]-x0[j])>r*1.9: a=a+e*((r-l)/l*w[i]/(w[i]+w[j])); c=c+1.0
        if c>0.0: d[i]=a/wp.max(1.0,c*0.45)
@wp.kernel
def addd(p:wp.array(dtype=wp.vec3),d:wp.array(dtype=wp.vec3)): i=wp.tid(); p[i]=p[i]+d[i]
@wp.kernel
def finish(x:wp.array(dtype=wp.vec3),p:wp.array(dtype=wp.vec3),v:wp.array(dtype=wp.vec3),h:float): i=wp.tid(); v[i]=(p[i]-x[i])/h; x[i]=p[i]

from wear import Wear
W=Wear("rig.npz","d/"); A=np.load(sys.argv[1]); G=A["G"].astype(float).copy(); N=len(G); sh=np.zeros((N,3)); sh[:,:2]=A["P"][:,0,:2]-A["P"][0,0,:2]; G[:,:,:,3]-=sh[:,None]; FL=A["flap"]          # he walks on the spot, the ground moves
BV,BF=W.B,W.g["BF"]; i,w=W.g["i_body"],W.g["w_body"]; lo=np.isin(np.take_along_axis(i,w.argmax(1)[:,None],1)[:,0],[W.K[n] for n in W.keep if any(t in n for t in("upleg","lowleg","foot","ball","root","spine0","spine1"))]); BF=BF[lo[BF].all(1)]; u=np.unique(BF); mp=np.full(len(BV),-1); mp[u]=np.arange(len(u)); BF=mp[BF]; o_=len(u); F_=W.g["BF"]; e_=np.cross(BV[F_[:,1]]-BV[F_[:,0]],BV[F_[:,2]]-BV[F_[:,0]]); Nb=np.stack([np.bincount(F_.ravel(),np.repeat(e_[:,c_],3),len(BV)) for c_ in range(3)],1); Nb/=np.linalg.norm(Nb,axis=1,keepdims=True)+1e-12; Nb*=np.sign((Nb*(BV-BV.mean(0))).sum()); q_=np.clip((.56-BV[:,2])/.10,0,1); BP=Nb*(.019*q_*q_*(3-2*q_))[:,None]          # the leg in its boot, closed: the hem cannot slip into the top
body_at=lambda f:W.skin("body",(BV+BP*min(1.,f/22.))[u],G[f],u)          # grows while he still stands, so that the cloth is pushed out and never begins inside
mv,mf=Z["m_v"].astype(float),Z["m_f"]; k=(mv[:,2]<1.10)&(np.abs(mv[:,0])<.45); mf=mf[:int(Z["m_ntr"])] if 0 else mf; mf=mf[k[mf].all(1)]; um=np.unique(mf); mq=np.full(len(mv),-1); mq[um]=np.arange(len(um)); mf=mq[mf]; mv=mv[um]; hull=lambda f:W.hull(mv,G[f],FL[f])
C=np.load("d/cloth.npz"); X0=C["s_v"].astype(float); T=Z["s_t"]; E=Z["s_e"]; n=len(X0); pin=Z["s_pin"].astype(bool); flat=Z["s_uv"]; nv=[o_,len(um)]; print("robe",n,"body",len(u),"hull",len(um),len(mf),"pins",pin.sum(),flush=True)
mesh=lambda v,f:wp.Mesh(points=A3(v),indices=wp.array(f.astype(np.int32).ravel(),dtype=int,device=D)); BM,AM=mesh(body_at(0),BF),mesh(hull(0),mf)
e=np.sort(np.concatenate([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]]),1); op=np.concatenate([T[:,2],T[:,0],T[:,1]]); key=e[:,0].astype(np.int64)*n+e[:,1]; o=np.argsort(key,kind="stable"); kk=key[o]; tw=np.flatnonzero(kk[1:]==kk[:-1]); Bn=np.stack([op[o][tw],op[o][tw+1]],1); L1=np.linalg.norm(flat[Bn[:,0]]-flat[Bn[:,1]],axis=1); r1=Z["s_r1"]
SUB=30; S1=sets(E,r1,r1,0.,n); S2=sets(Bn,L1,L1,.5,n); w_=np.where(pin,0,1.); Wt=wp.array(w_.astype(np.float32),device=D); SL=wp.zeros(n,dtype=float,device=D); h=1/24/SUB; pins=lambda f:np.einsum("ij,nj->ni",G[f,0,:,:3],X0[pin])+G[f,0,:,3]
x,p,v,d=A3(X0),A3(X0),A3(0*X0),A3(0*X0); x0=A3(np.c_[flat,0*flat[:,:1]]); gr=wp.HashGrid(128,128,128,device=D); pi=wp.array(np.flatnonzero(pin).astype(np.int32),device=D)
@wp.kernel
def setpin(x:wp.array(dtype=wp.vec3),p:wp.array(dtype=wp.vec3),i:wp.array(dtype=int),a:wp.array(dtype=wp.vec3),b:wp.array(dtype=wp.vec3),t:float): j=i[wp.tid()]; q=a[wp.tid()]*(1.0-t)+b[wp.tid()]*t; x[j]=q; p[j]=q
@wp.kernel
def lerp(o:wp.array(dtype=wp.vec3),a:wp.array(dtype=wp.vec3),b:wp.array(dtype=wp.vec3),t:float): i=wp.tid(); o[i]=a[i]*(1.0-t)+b[i]*t
@wp.kernel
def maxstep(p:wp.array(dtype=wp.vec3),x:wp.array(dtype=wp.vec3),m:float):
    i=wp.tid(); q=p[i]-x[i]; l=wp.length(q)
    if l>m: p[i]=x[i]+q*(m/l)
out=np.zeros((N,n,3),np.float32); b0,h0,q0=A3(body_at(0)),A3(hull(0)),A3(pins(0)); t0=time.time()
for f in range(N):
    b1,h1,q1=A3(body_at(f)),A3(hull(f)),A3(pins(f))
    for s in range(SUB):
        t=(s+1)/SUB; wp.launch(lerp,nv[0],inputs=[BM.points,b0,b1,t],device=D); wp.launch(lerp,nv[1],inputs=[AM.points,h0,h1,t],device=D); BM.refit(); AM.refit(); wp.launch(predict,n,inputs=[x,v,p,Wt,h,9.8,.9965],device=D); wp.launch(setpin,len(pi),inputs=[x,p,pi,q0,q1,t],device=D)
        for it in range(3):
            for I,a,b,kq,S in(S1,S2):
                for a_,b_ in S: wp.launch(dist,b_-a_,inputs=[p,Wt,I,a,b,1.,kq,a_],device=D)
        if s%2==0: gr.build(p,.0052); wp.launch(selfhit,n,inputs=[gr.id,p,x0,Wt,d,.0052],device=D); wp.launch(addd,n,inputs=[p,d],device=D)
        wp.launch(held,n,inputs=[p,x,Wt,AM.id,.15,SL,0],device=D); wp.launch(body,n,inputs=[p,x,Wt,BM.id,.007,.2],device=D); wp.launch(maxstep,n,inputs=[p,x,.006],device=D); wp.launch(finish,n,inputs=[x,p,v,h],device=D)
    b0,h0,q0=b1,h1,q1; out[f]=x.numpy()+sh[f]
    if f%24==0: l=np.linalg.norm(out[f][E[:,0]]-out[f][E[:,1]],axis=1)/r1; print(f,"speed",np.percentile(np.linalg.norm(v.numpy(),axis=1),[50,99]).round(2),"stretch",np.percentile(l,[1,50,99]).round(3),round(time.time()-t0),"s",flush=True)
np.savez(sys.argv[2],skirt=out); print("SIM")
