"""dragon.py: a living dragon for Blender 4.5: a carved head on a body of single scales, belly plates, back fins and mane that follows any path, picture by picture.

    from dragon import Dragon
    d = Dragon(head=obj, r=1.35, pose="sleep")                              # obj: sculpture of the head, or None
    d = Dragon(head=obj, r=4.0, pose="ring", at=(0,150,24), a1=30, turn=5)  # round a centre (the sun), degrees a second
    d = Dragon(head=obj, r=2.8, pose="rise", way=[(x,y,z),...], s0=110, v=21)  # flies along the way: s0 metres at t=0, v metres a second
    d.tick(seconds)                                                         # for every picture, before rendering

head: origin about in the middle of the neck, looks along -Y, up is Z, already in metres; the base of the sculpture cut off for ring and rise.
r: radius of the neck in metres; everything else grows with it. length: metres of the body (default 49 r). snow: 0..1 on what looks up.
sleep: at=(x,y,z) moves the place, coil=[(x,y,z),...] another lair (tail first, neck last), head_at=(x,y,z), yaw, pitch of the head in degrees.
cols: scales side by side (23), wave: metres of swinging in flight, whiskers: False without barbels."""
import bpy, math, numpy as np
from mathutils import Vector, Matrix
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); un=lambda v:v/(np.linalg.norm(v,axis=-1,keepdims=True)+1e-12)
COIL=[(4.6,4.1,.12),(6.4,4.9,.28),(8.6,7.4,.55),(10.4,11.5,.95),(10.6,16.8,1.15),(7.4,22.6,1.2),(.5,25.6,1.25),(-7.2,23.2,1.3),(-11.0,17.4,1.35),(-9.6,12.0,1.25),(-5.2,9.9,.85),(-.2,9.7,.42),(4.4,10.9,.95),(5.9,14.6,1.45),(3.9,18.9,1.9),(-.6,20.2,2.0),(-4.1,17.9,1.6),(-2.9,14.9,.6),(-.3,13.4,-.6),(0.,12.7,-.3)]
def grid(n,m): i=np.arange(n*m).reshape(n,m); return np.stack([i[:-1,:-1],i[:-1,1:],i[1:,1:],i[1:,:-1]],-1).reshape(-1,4)
class Mat:
    def __init__(s,n): s.m=bpy.data.materials.new(n); s.m.use_nodes=True; s.t=s.m.node_tree; s.b=s.t.nodes["Principled BSDF"]
    def n(s,k,o=0,**kw):
        q=s.t.nodes.new("ShaderNode"+k)
        for a,x in kw.items():
            if a.startswith("i_"): i=q.inputs[int(a[2:])] if a[2:].isdigit() else q.inputs[a[2:].replace("_"," ")]; (s.t.links.new(x,i) if hasattr(x,"links") else setattr(i,"default_value",x))
            else: setattr(q,a,x)
        return q.outputs[o]
    def ma(s,op,*a): return s.n("Math",operation=op,**{f"i_{i}":x for i,x in enumerate(a)})
    def mix(s,f,a,b):
        q=s.t.nodes.new("ShaderNodeMix"); q.data_type="RGBA"
        for i,x in((0,f),(6,a),(7,b)): s.t.links.new(x,q.inputs[i]) if hasattr(x,"links") else setattr(q.inputs[i],"default_value",x if i==0 else (*x,1))
        return q.outputs[2]
    def ramp(s,x,a,b,lo=0.,hi=1.): return s.n("MapRange",interpolation_type="SMOOTHSTEP",i_0=x,i_1=a,i_2=b,i_3=lo,i_4=hi)
    def set(s,k,x): i=s.b.inputs[k]; s.t.links.new(x,i) if hasattr(x,"links") else setattr(i,"default_value",(*x,1) if isinstance(x,tuple) and len(x)==3 else x)
    def at(s,n,o=2): return s.n("Attribute",o,attribute_name=n)
def cr(P,n=2600,tail=None):          # smooth way through points, even steps
    P=np.asarray(P,float); q=np.concatenate([[2*P[0]-P[1]],P,[2*P[-1]-P[-2]]]); o=[]
    for i in range(len(P)-1):
        a,b,c,d=q[i:i+4]; ta=np.linalg.norm(b-a)**.5; tb=np.linalg.norm(c-b)**.5; tc=np.linalg.norm(d-c)**.5; m1=(c-b)+tb*((b-a)/ta-(c-a)/(ta+tb)); m2=(c-b)+tb*((d-c)/tc-(d-b)/(tb+tc)); u=np.linspace(0,1,60,endpoint=False)[:,None]; o.append((2*(b-c)+m1+m2)*u**3+(3*(c-b)-2*m1-m2)*u**2+m1*u+b)
    o=np.concatenate(o+[P[-1:]]); d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(o,axis=0),axis=1))]; s=np.linspace(0,d[-1],n); o=np.stack([np.interp(s,d,o[:,c]) for c in range(3)],1)
    for _ in range(12): o[1:-1]=.5*o[1:-1]+.25*(o[2:]+o[:-2])
    return o
class Dragon:
    def __init__(s,head=None,r=1.35,pose="sleep",length=None,snow=None,whiskers=True,head_at=None,**cfg):
        s.c=dict(cfg); s.k=r/.15; s.pose=pose; s.snow=(1. if pose=="sleep" else 0.) if snow is None else snow; s.r0=r; s.LEN=length or 49*r; s.objs=[]; s.ho=head
        if head_at: s.c["head"]=head_at
        s.body(); s.wh=[]; whiskers and s.whiskers(); s.tick(0.); print("dragon",pose,"body",round(s.LEN,1),"m, scales",s.ns,flush=True)
    # ------------------------------------------------ the body, in numbers along and round it
    def body(s):
        L=s.LEN; r0=s.r0; rng=np.random.default_rng(5); s.rb=lambda d:r0*np.interp(d/L,[0,.03,.10,.22,.40,.62,.85,.95,1.],[.10,.16,.34,.62,.90,1.05,1.03,.94,.88]); D_,H_,PH,OF,SU,SV,CV,KD,F=[],[],[],[],[],[],[],[],[]; b0=0
        def patch(d,ph,h,of,u,v,cv,kind):          # (k,n,m) arrays
            nonlocal b0; K,n,m=d.shape; f=grid(n,m); F.append((f[None]+np.arange(K)[:,None,None]*n*m).reshape(-1,4)+b0); b0+=K*n*m; [q.append(np.broadcast_to(a,d.shape).ravel()) for q,a in((D_,d),(PH,ph),(H_,h),(OF,of),(SU,u),(SV,v),(CV,cv))]; KD.append(np.full(d.size,kind,float))
        core=np.linspace(0,L,1200); A,B=np.meshgrid(core,np.linspace(0,2*np.pi,49),indexing="ij"); patch(A[None],B[None],np.full((1,)+A.shape,-.004*r0/1.3),0.,0.,0.,1.,0.)
        NW=int(s.c.get("cols",23)); arc=math.radians(250); d=.05; rows=[]
        while d<L-.02: w=s.rb(d)*arc/NW; rows.append((d,w)); d+=max(w,.02)*.64
        rows=np.array(rows); nu,nv=s.c.get("fine",(9,9)); U,V=np.meshgrid(np.linspace(-1,1,nu),np.linspace(0,1,nv),indexing="ij"); wid=np.where(V<.42,1.,np.sqrt(np.clip(1-((V-.42)/.58)**2,0,1))**.9)*.99; s.ns=len(rows)*NW
        for a in range(NW):
            j=np.arange(len(rows)); off=(j%2)*.5-.25; ph=((a+.5+off)/NW-.5)*arc; dd,w=rows[:,0],rows[:,1]; ln=w*1.60; jit=rng.normal(0,.035,(len(j),3)); r=s.rb(dd); ds=dd[:,None,None]-ln[:,None,None]*(V[None]-.35)*(1+jit[:,:1,None]); pp=ph[:,None,None]+(U*wid)[None]*(w/2/r)[:,None,None]*1.05+(jit[:,1]*.25*w/r)[:,None,None]*V[None]; h=w[:,None,None]*(.05+.25*V[None]**1.35+(.10+.05*jit[:,2:,None]*5)*(1-np.abs(U[None])**1.5)*(1-.4*V[None])-.10*np.abs(U[None])**3-.05*S_((V[None]-.86)/.14)); patch(np.clip(ds,0,L),pp,h,0.,U[None]*wid[None],V[None]+a*3+j[:,None,None]*7.,np.clip(1-V*1.2,0,1)[None]*.85+.25*np.abs(U)[None]**4,1.)
        d=.10; Ds,Hs=[],[]; bb=math.radians(125); nu,nv=21,8; U,V=np.meshgrid(np.linspace(-1,1,nu),np.linspace(0,1,nv),indexing="ij")
        while d<L-.05: r=s.rb(d); w=r*.34; Hs.append(r*(.02+.10*V**1.2-.05*np.abs(U)**6-.03*S_((V-.86)/.14))); Ds.append(np.clip(d-w*1.35*(V-.3),0,L)); d+=w
        patch(np.array(Ds),(np.pi+U*(np.pi-bb))[None],np.array(Hs),0.,U[None],V[None],np.clip(1-V*1.3,0,1)[None],2.)
        d=L*.02; q=np.linspace(0,1,16); c0=np.linspace(0,2*np.pi,11); i_=0; A=[[],[],[],[]]
        while d<L-.3*r0:          # flames along the back
            r=s.rb(d); H=r*(.62+.20*math.sin(i_*2.1)+.10*math.sin(i_*.7)); wd=r*.40; W_=np.sin(np.pi*np.clip(q*.90+.10,0,1))**.7*(1-q)**.6*wd+.0008*r; back=H*(.95*q**1.6+.13*np.sin(q*np.pi)); A[0].append(np.clip(d-back[None]+np.cos(c0)[:,None]*W_[None],0,L)); A[1].append(np.broadcast_to(r*.02+H*q[None]*.95,(11,16))); A[2].append(np.sin(c0)[:,None]*(.22*W_+.004*r)[None]); A[3].append(np.broadcast_to((1-q)**2*.8,(11,16))); d+=r*.36; i_+=1
        patch(np.array(A[0]),np.zeros((1,1,1)),np.array(A[1]),np.array(A[2]),np.cos(c0)[None,:,None],q[None,None],np.array(A[3]),3.)
        # locks: at the tail a brush, before the head a collar that goes over into the mane
        def locks(d0,n,Lk,back,rows,ks=1.):
            nu,nv=9,22; q=np.linspace(0,1,nv); c0=np.linspace(0,2*np.pi,nu); A=[[],[],[],[]]
            for rw in range(rows):
                for i in range(n):
                    if back>0 and abs(((i+.5*rw)/n*2*np.pi+np.pi)%(2*np.pi)-np.pi)>math.radians(118): continue
                    ph0=(i+.5*rw)*2*np.pi/n+rng.normal(0,.05); r=s.rb(d0); L1=Lk*r*(1+.28*math.sin(i*2.3+rw)+rng.normal(0,.08))*(1-.10*rw); wd=2*np.pi*r/n*.95*ks*np.sin(np.pi*np.clip(q*.90+.10,0,1))**.7*(1-q)**.45+.002*r; bend=(.20*np.sin(q*4.2+i*1.1)+rng.normal(0,.10))*q; A[0].append(np.clip(np.broadcast_to(d0+back*(.03*r-L1*q-.10*r*rw),(nu,nv)),-9e9,9e9)); A[1].append(ph0+bend[None]+np.cos(c0)[:,None]*wd[None]*.5/r); A[2].append((.03+.10*np.sin(q*2.6)+.10*q**2.2+.035*rw)[None]*r+np.sin(c0)[:,None]*(.26*wd)[None]); A[3].append(np.broadcast_to((1-q)*.45,(nu,nv)))
            patch(np.array(A[0]),np.array(A[1]),np.array(A[2]),0.,np.cos(c0)[None,:,None],q[None,None],np.array(A[3]),3.)
        locks(L-.05*r0,17,3.2,1,6); locks(L*.035,11,7.5,1,4,1.1)
        s.d,s.ph,s.h,s.of=[np.concatenate(q) for q in(D_,PH,H_,OF)]; s.cs,s.sn=np.cos(s.ph),np.sin(s.ph); s.rad=s.rb(np.clip(s.d,0,L))*(1+.10*s.cs**2)+s.h; n=len(s.d); me=bpy.data.meshes.new("dbody"); f=np.concatenate(F); me.from_pydata(np.zeros((n,3)).tolist(),[],f.tolist()); me.polygons.foreach_set("use_smooth",np.ones(len(f),bool)); me.attributes.new("su","FLOAT_VECTOR","POINT").data.foreach_set("vector",np.stack([np.concatenate(SU),np.concatenate(SV),np.concatenate(KD)],1).astype(np.float32).ravel()); me.attributes.new("cav","FLOAT","POINT").data.foreach_set("value",np.concatenate(CV).astype(np.float32)); me.attributes.new("along","FLOAT_VECTOR","POINT").data.foreach_set("vector",np.stack([s.d/r0,s.ph,0*s.d],1).astype(np.float32).ravel()); o=bpy.data.objects.new("dbody",me); bpy.context.scene.collection.objects.link(o); s.bo=o; s.objs.append(o)
        m=Mat("dragon scales"); su=m.at("su",1); u,v,k=m.n("SeparateXYZ",0,i_Vector=su),m.n("SeparateXYZ",1,i_Vector=su),m.n("SeparateXYZ",2,i_Vector=su); vf=m.ma("FRACT",v); al=m.at("along",1); ca=m.at("cav"); n1=m.n("TexNoise",i_Vector=al,i_Scale=1.3,i_Detail=7.); n2=m.n("TexNoise",i_Vector=al,i_Scale=26.,i_Detail=6.,i_Roughness=.65); isS=m.ma("COMPARE",k,1.,.5); isB=m.ma("COMPARE",k,2.,.5); isM=m.ma("COMPARE",k,3.,.5); fl=m.ma("FLOOR",v); rn=m.n("TexWhiteNoise",0,noise_dimensions="1D",i_1=fl) if 0 else m.n("TexNoise",i_Vector=m.n("CombineXYZ",i_0=fl,i_1=m.ma("MULTIPLY",fl,.37)),i_Scale=3.1)
        sc=m.mix(m.ramp(n1,.3,.7),(.125,.0075,.0055),(.235,.016,.009)); sc=m.mix(m.ramp(rn,.35,.65,0.,.55),sc,(.32,.030,.012)); edge=m.ma("MULTIPLY",m.ramp(vf,.80,.95),m.ramp(m.ma("ABSOLUTE",u),1.2,.2)); sc=m.mix(m.ma("MULTIPLY",edge,.55),sc,(.62,.24,.05)); be=m.mix(m.ramp(n1,.3,.7),(.36,.19,.045),(.55,.33,.10)); ma=m.mix(m.ma("POWER",vf,1.5),(.085,.006,.005),(.30,.030,.012)); c=m.mix(isB,m.mix(isM,sc,ma),be); c=m.mix(m.ma("MULTIPLY",ca,.88),c,(.012,.0012,.0012)); c=m.mix(m.ma("MULTIPLY",m.ramp(n2,.55,.8),.35),c,(.05,.01,.008))
        nz=m.n("SeparateXYZ",2,i_Vector=m.n("NewGeometry",1)); W=m.n("NewGeometry",0); n3=m.n("TexNoise",i_Vector=W,i_Scale=.9,i_Detail=7.,i_Roughness=.6); sn=m.ma("MULTIPLY",m.ramp(m.ma("ADD",m.ma("ADD",nz,m.ma("MULTIPLY",ca,.22)),m.ma("MULTIPLY",m.ma("SUBTRACT",n3,.5),1.5)),.52,.84),.95*s.snow); m.set("Base Color",m.mix(sn,c,(.80,.86,.95))); m.set("Roughness",m.ma("ADD",m.ma("MULTIPLY_ADD",n2,.22,.24),m.ma("MULTIPLY",sn,.35))); m.set("Metallic",m.ma("MULTIPLY",m.ma("MULTIPLY",isS,m.ma("SUBTRACT",1.,sn)),.25)); m.set("Coat Weight",m.ma("MULTIPLY",m.ma("SUBTRACT",1.,sn),.35)); m.set("Coat Roughness",.22); ring=m.ma("SINE",m.ma("MULTIPLY",m.ma("ADD",m.ma("MULTIPLY",vf,1.),m.ma("MULTIPLY",m.ma("MULTIPLY",u,u),-.35)),44.)); stre=m.ma("SINE",m.ma("MULTIPLY",u,30.)); hh=m.ma("ADD",m.ma("ADD",m.ma("MULTIPLY",ring,m.ma("MULTIPLY",isS,.16)),m.ma("MULTIPLY",stre,m.ma("MULTIPLY",isM,.35))),m.ma("ADD",m.ma("MULTIPLY",n2,.9),m.ma("MULTIPLY",sn,.8))); m.set("Normal",m.n("Bump",i_Strength=.6,i_Distance=.010*r0,i_Height=hh)); me.materials.append(m.m)
    def whiskers(s):
        s.wh=[]; n,q=60,10; m=Mat("whisker"); m.set("Base Color",(.16,.016,.009)); m.set("Roughness",.38); ix=np.arange(n*q).reshape(n,q); F=np.stack([ix[:-1],np.roll(ix,-1,1)[:-1],np.roll(ix,-1,1)[1:],ix[1:]],-1).reshape(-1,4)
        for sd in(-1,1): me=bpy.data.meshes.new("whisker"); me.from_pydata(np.zeros((n*q,3)).tolist(),[],F.tolist()); me.polygons.foreach_set("use_smooth",np.ones(len(F),bool)); me.materials.append(m.m); o=bpy.data.objects.new("whisker",me); bpy.context.scene.collection.objects.link(o); s.wh.append((o,sd)); s.objs.append(o)
    # ------------------------------------------------ where it lies or flies
    def way(s,t):
        """-> path of the body tail to head (n,3), matrix of the head"""
        k=s.k; br=math.sin(2*math.pi*t/5.2)
        if s.pose=="sleep":
            if not hasattr(s,"P0"): s.P0=cr(np.array(s.c.get("coil",COIL),float)*[1,1,1]+np.array(list(s.c.get("at",(0,0,0))),float))
            M=Matrix.Translation(Vector(s.c.get("at",(0,0,0)))+Vector(s.c.get("head",(.15,12.35,3.18)))+Vector((0,0,.035*br)))@Matrix.Rotation(math.radians(s.c.get("yaw",4)),4,"Z")@Matrix.Rotation(math.radians(s.c.get("pitch",9)+.35*br),4,"X"); return s.P0,M
        c=np.array(s.c.get("at",(0,150,20)),float)
        if s.pose=="ring":
            R=s.c.get("R",33.)*k/31.; a1=math.radians(s.c.get("a1",38)+s.c.get("turn",7.)*t); n=900; b=a1-np.linspace(s.LEN/R,0,n); wob=np.sin(np.linspace(0,9,n)+t*.5); r=R*(1+.045*wob); tl=np.linspace(1,0,n)**2; r=r*(1+.30*tl); P=np.stack([np.sin(b)*r,.22*R*np.cos(b*1.0+.8)+.05*R*wob,np.cos(b)*r],1); hd=P[-1]*np.array([1,1,1.]); T=un(P[-1]-P[-8]); up=un(P[-1]*[1,.0,1]); 
            # the neck lifts outward and the head looks along the way
            m=int(n*.16); w=np.linspace(0,1,m)[:,None]; e=P[-m]+un(P[-m]-P[-m-4])*R*.42+up*R*.30; p0,p1=P[-m],e; t0=un(P[-m]-P[-m-4])*R*.62; t1=(up*.92+T*.4)*R*.40; P[-m:]=(2*(p0-p1)+t0+t1)*w**3+(3*(p1-p0)-2*t0-t1)*w**2+t0*w+p0; f=un(T*1.0-up*.45+np.array(s.c.get("look",(0,-.35,0)))); u=un(up-f*(up@f)); x=np.cross(-f,u) ; M=Matrix([[x[j],-f[j],u[j],0] for j in range(3)]+[[0,0,0,1]]).transposed().transposed(); o=e+u*.33*k; M=Matrix.Translation(o+c)@M; P=P+c; return P,M
        # rise: the body follows the head along a curve in the air
        s0=s.c.get("s0",20.)+s.c.get("v",9.)*t
        if not hasattr(s,"C0"): s.C0=cr(s.c["way"],6000); s.CL=np.linalg.norm(np.diff(s.C0,axis=0),axis=1).sum()
        g=lambda x:np.stack([np.interp(x,np.linspace(0,s.CL,6000),s.C0[:,j]) for j in range(3)],-1); q=s0-np.linspace(s.LEN,0,1100); wv=s.c.get("wave",1.); ed=S_((s0-q)/(1.2*k))*.85+.15; und=np.stack([.9*np.sin(q*.105+t*.9),.6*np.sin(q*.08+1.),1.0*np.sin(q*.092-t*.8+.8)],1)*wv*ed[:,None]; P=g(np.maximum(q,0))+und; P[q<0]=P[q>=0][0]+(q[q<0])[:,None]*un(s.C0[1]-s.C0[0]); T=un(g(s0)-g(s0-2.)); up=np.array([0,0,1.]); up=un(up-T*(up@T)); m=90; w=np.linspace(0,1,m)[:,None]; p0=P[-m].copy(); L1=np.linalg.norm(P[-1]-p0); p1=p0+T*L1*.70+up*.36*k; t0=un(P[-m]-P[-m-3])*L1; t1=(up*.85+T*.5)*L1; P[-m:]=(2*(p0-p1)+t0+t1)*w**3+(3*(p1-p0)-2*t0-t1)*w**2+t0*w+p0; f=un(T+np.array(s.c.get("look",(0,0,-.12)))); u=un(up-f*(up@f)); x=np.cross(-f,u); o=p1+u*.33*k; M=Matrix.Translation(o)@Matrix([[x[j],-f[j],u[j],0] for j in range(3)]+[[0,0,0,1]]); return P,M
    def tick(s,t):
        P,M=s.way(t); s.ho and setattr(s.ho,"matrix_world",M); still=s.pose=="sleep"
        if not (still and getattr(s,"laid",False)):
            D=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]; D*=s.LEN/D[-1]; T=un(np.gradient(P,axis=0)); up=np.array([0,0,1.]); O=np.empty_like(T); 
            if s.pose=="ring": c=np.array(s.c.get("at",(0,150,20)),float); O=un((P-c)*[1,.15,1])
            else: O[:]=up
            O=un(O-T*(O*T).sum(1,keepdims=True)); 
            for _ in range(80): O[1:-1]=.5*O[1:-1]+.25*(O[2:]+O[:-2]); O=un(O-T*(O*T).sum(1,keepdims=True))
            B=np.cross(T,O); d=np.clip(s.d,0,s.LEN); a=np.stack([np.interp(d,D,A[:,j]) for A in(P,O,B) for j in range(3)],1); o,b=a[:,3:6],a[:,6:9]; X=a[:,:3]+(o*s.cs[:,None]+b*s.sn[:,None])*s.rad[:,None]+b*s.of[:,None]; over=s.d-d; ov=np.abs(over)>1e-9; 
            if ov.any(): X[ov]+=np.where(over[ov]<0,1,1)[:,None]*over[ov][:,None]*(T[0] if (over[ov]<0).all() else T[0])
            s.bo.data.vertices.foreach_set("co",X.astype(np.float32).ravel()); s.bo.data.update(); s.laid=True
        k=s.k; n,q=60,10; w=np.linspace(0,1,n)
        for o,sd in s.wh:          # long barbels from beside the nose
            p=np.stack([sd*(.055+.24*w**.8+.05*np.sin(w*5+t*1.1+sd)*w),-.47+.16*w+.05*np.sin(w*6-t*.9)*w,-.035+.10*np.sin(w*2.6)-.30*w**2+.03*np.sin(w*7-t*1.3)*w],1) if s.pose=="sleep" else np.stack([sd*(.055+.22*w**.8+.05*np.sin(w*6+t*2.1)*w),-.51+.75*w+.05*np.sin(w*6-t*1.9)*w,-.03+.10*np.sin(w*3.)+.05*np.sin(w*8-t*2.4)*w],1)
            p*=k; T=un(np.gradient(p,axis=0)); a=un(np.cross(T,[0,0,1.])); b=np.cross(T,a); r=(.0044*(1-w)**.8+.0005)*k*(1-.35*np.exp(-w/.02)); c=np.arange(q)/q*2*np.pi; X=p[:,None]+(a[:,None]*np.cos(c)[None,:,None]+b[:,None]*np.sin(c)[None,:,None])*r[:,None,None]; o.data.vertices.foreach_set("co",X.astype(np.float32).ravel()); o.data.update(); o.matrix_world=M
        s.M=M
