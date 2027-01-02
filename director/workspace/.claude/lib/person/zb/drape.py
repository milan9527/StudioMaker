"""drape.py cut.npz out.npz : robe let down on the body, inside the armour (Warp, XPBD)"""
import sys,time,numpy as np,warp as wp; wp.init(); D="cuda:0"; Z=np.load(sys.argv[1]); OUT={}; A3=lambda a:wp.array(np.asarray(a,np.float32),dtype=wp.vec3,device=D)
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
        if s>2.5: u=u*(2.5/s)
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
            elif s>0.0 and wp.length(d-n*s)<0.003: p[i]=p[i]-n*wp.min(s,0.004); e=p[i]-x[i]; e=e-n*wp.dot(e,n); p[i]=p[i]-e*mu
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
mesh=lambda v,f:wp.Mesh(points=A3(v),indices=wp.array(f.astype(np.int32).ravel(),dtype=int,device=D)); BM,AM=mesh(Z["body_v"],Z["body_f"]),mesh(Z["m_v"],Z["m_f"])
def run(k,sec,sub,bendk,th,selfr,flat=None,grav=9.8):
    t0=time.time(); X=Z[k+"_x"]; T=Z[k+"_t"]; n=len(X); E=Z[k+"_e"]; w=np.where(Z[k+"_pin"],0,1.); e=np.sort(np.concatenate([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]]),1); op=np.concatenate([T[:,2],T[:,0],T[:,1]]); key=e[:,0].astype(np.int64)*n+e[:,1]; o=np.argsort(key,kind="stable"); kk=key[o]; tw=np.flatnonzero(kk[1:]==kk[:-1]); B=np.stack([op[o][tw],op[o][tw+1]],1); r1=dict(zip((E[:,0].astype(np.int64)*n+E[:,1]).tolist(),Z[k+"_r1"].tolist())); r0=dict(zip((E[:,0].astype(np.int64)*n+E[:,1]).tolist(),Z[k+"_r0"].tolist())); rt=np.array([r1[a]/max(r0[a],1e-9) for a in kk[tw].tolist()]); L0=np.linalg.norm(X[B[:,0]]-X[B[:,1]],axis=1); L1=np.linalg.norm(flat[B[:,0]]-flat[B[:,1]],axis=1) if flat is not None else L0*rt
    S1=sets(E,Z[k+"_r0"],Z[k+"_r1"],0.,n); S2=sets(B,L0,L1,bendk,n); x,p,v,d=A3(X),A3(X),A3(0*X),A3(0*X); W=wp.array(w.astype(np.float32),device=D); SL=wp.array((Z['b_arm'] if k=='b' else np.zeros(n)).astype(np.float32),dtype=float,device=D); x0=A3(np.c_[flat,0*flat[:,:1]] if flat is not None else X); gr=wp.HashGrid(128,128,128,device=D); h=1/24/sub; N=int(sec*24)
    for f in range(N):
        tt=min(1.,f/(N*.45)); damp=.9985 if f<N*.6 else .992
        for s in range(sub):
            wp.launch(predict,n,inputs=[x,v,p,W,h,grav,damp],device=D)
            for it in range(3):
                for I,a,b,kq,S in(S1,S2):
                    for a_,b_ in S: wp.launch(dist,b_-a_,inputs=[p,W,I,a,b,tt,kq,a_],device=D)
            if s%2==0: gr.build(p,selfr); wp.launch(selfhit,n,inputs=[gr.id,p,x0,W,d,selfr],device=D); wp.launch(addd,n,inputs=[p,d],device=D)
            wp.launch(body,n,inputs=[p,x,W,BM.id,th,.25],device=D); wp.launch(held,n,inputs=[p,x,W,AM.id,.15,SL,int(Z['m_ntr'])],device=D); wp.launch(finish,n,inputs=[x,p,v,h],device=D)
        if f%12==0: sp=np.linalg.norm(v.numpy(),axis=1); print(k,f,"speed",np.percentile(sp,[50,99]).round(3),round(time.time()-t0),"s",flush=True)
    OUT[k+"_v"]=x.numpy(); OUT[k+"_f"]=Z[k+"_q"]; q=x.numpy(); l=np.linalg.norm(q[E[:,0]]-q[E[:,1]],axis=1)/Z[k+"_r1"]; print(k,"stretch",np.percentile(l,[1,50,99]).round(3))
W_=sys.argv[3] if len(sys.argv)>3 else "bs"
if "b" in W_: run("b",3.2,26,.16,.006,.0050)
if "s" in W_: run("s",3.6,26,.7,.008,.0052,Z["s_uv"])
np.savez(sys.argv[2],**OUT); print("DRAPED")
