"""fire.py : fires out of flu.py as volumes with lamps that agree with the flame; embers; cards for far ships. cwd needs nature/sim/KIND/fNNNN.npz, meta.npz
Fire(kind,at,scale=1,rot=yaw in radians,seed,t0=seconds when it is lit,gain=1).tick(i) ; i = picture of the shot (24/s)"""
import os,math,numpy as np
os.environ["OPENVDB_DISABLE_DELAYED_LOAD"]="1"          # else threads race for the leaves and blocks of the flame go missing
try: import bpy; from mathutils import Matrix; from bk import *
except ImportError: pass
DIR=os.environ.get("FIREDIR") or next((d for d in("nature/sim","sim") if os.path.isdir(d)),"nature/sim")
#        lit at once?   size of the flame (m), emission per metre, smoke per metre, watts per m3 of flame
INFO=dict(fireboat=(0,1.7,1.,1.1,700.),bigA=(1,2.6,1.,.5,420.),bigB=(1,2.6,1.,.5,420.),sail=(0,.8,1.,1.,1500.),planks=(0,.45,1.,1.2,2000.),torch=(1,.045,1.,2.5,60000.),banner=(0,.16,1.,1.4,9000.),fireboat_far=(0,1.3,1.,1.1,700.),bigA_far=(1,2.6,1.,.5,420.),bigB_far=(1,2.6,1.,.5,420.))
FIRECOL=(1.,.42,.13)
def fire_mat(name,thick,dens,gain=1.,smokecol=(.13,.11,.095)):
    m=bpy.data.materials.new("fire "+name); m.use_nodes=True; t=m.node_tree; t.nodes.clear(); N=t.nodes.new; K=t.links.new; o=N("ShaderNodeOutputMaterial"); v=N("ShaderNodeVolumePrincipled"); K(v.outputs[0],o.inputs["Volume"]); f=N("ShaderNodeAttribute"); f.attribute_name="flame"; s=N("ShaderNodeAttribute"); s.attribute_name="smoke"
    v.inputs["Anisotropy"].default_value=.25; v.inputs["Color"].default_value=(*smokecol,1); v.inputs["Density Attribute"].default_value=""; 
    r=N("ShaderNodeValToRGB"); K(f.outputs[2],r.inputs[0]); E=r.color_ramp; E.interpolation="EASE"; P=[(0.,(0,0,0)),(.04,(.10,.004,.0)),(.12,(.55,.055,.004)),(.27,(1.,.15,.012)),(.52,(1.,.29,.022)),(.82,(1.,.41,.038)),(1.,(1.,.48,.055))]
    while len(E.elements)<len(P): E.elements.new(.5)
    for e,(x,c) in zip(E.elements,P): e.position=x; e.color=(*c,1)
    k=N("ShaderNodeValToRGB"); K(f.outputs[2],k.inputs[0]); B=k.color_ramp; B.interpolation="LINEAR"; Q=[(0.,0.),(.08,.01),(.22,.09),(.42,.40),(.72,1.),(1.,1.)]
    while len(B.elements)<len(Q): B.elements.new(.5)
    for e,(x,c) in zip(B.elements,Q): e.position=x; e.color=(c,c,c,1)
    g=N("ShaderNodeMath"); g.operation="MULTIPLY"; K(k.outputs[0],g.inputs[0]); g.inputs[1].default_value=gain*2./thick; K(g.outputs[0],v.inputs["Emission Strength"]); K(r.outputs[0],v.inputs["Emission Color"])
    d=N("ShaderNodeMath"); d.operation="MULTIPLY_ADD"; K(s.outputs[2],d.inputs[0]); d.inputs[1].default_value=dens; a=N("ShaderNodeMath"); a.operation="MULTIPLY"; K(f.outputs[2],a.inputs[0]); a.inputs[1].default_value=2./thick; K(a.outputs[0],d.inputs[2]); u=N("ShaderNodeMapRange"); K(f.outputs[2],u.inputs[0]); u.inputs[1].default_value=.08; u.inputs[2].default_value=.42; u.inputs[3].default_value=1.; u.inputs[4].default_value=.55; w=N("ShaderNodeMath"); w.operation="MULTIPLY"; K(d.outputs[0],w.inputs[0]); K(u.outputs[0],w.inputs[1]); K(w.outputs[0],v.inputs["Density"]); return m,g,d
def live(a):          # nothing under .004 ; a grain in even places, or the block is stored as one tile that Cycles leaves out
    a=np.where(a<.004,0,a).astype(np.float32); a[::2,::2,::2]*=.996
    return a
def load(kind,i):          # -> flame, origin, smoke, origin (floats, metres of the local frame)
    z=np.load(f"{DIR}/{kind}/f{i:04d}.npz"); return z["f"].astype(np.float32)/51,z["fo"],(z["s"].astype(np.float32)/85)**2*2,z["so"]
def dark(o,lamp=False):          # the lamps of the fires do not light the flames and the smoke themselves (that washes them out)
    c=bpy.data.collections.get("no fire light") or bpy.data.collections.new("no fire light")
    if lamp: o.light_linking.receiver_collection=c; return
    c.objects.link(o)
    for q in c.collection_objects:
        if q.light_linking.link_state!="EXCLUDE": q.light_linking.link_state="EXCLUDE"
GLOW=dict(fireboat=(6.,.30),bigA=(13.,.08),bigB=(13.,.08),sail=(5.,.3),planks=(2.,.5),banner=(3.,.5))
def under(m,g,H=22.,z0=0.):          # smoke glows from the fire beneath it
    t=m.node_tree; v=next(n for n in t.nodes if n.type=="PRINCIPLED_VOLUME"); N=t.nodes.new; K=t.links.new; s_=next(n for n in t.nodes if n.type=="ATTRIBUTE" and n.attribute_name=="smoke"); p=N("ShaderNodeNewGeometry"); x=N("ShaderNodeSeparateXYZ"); K(p.outputs["Position"],x.inputs[0]); e=N("ShaderNodeMath"); e.operation="MULTIPLY_ADD"; K(x.outputs[2],e.inputs[0]); e.inputs[1].default_value=-1/H; e.inputs[2].default_value=z0/H; h=N("ShaderNodeMath"); h.operation="EXPONENT"; K(e.outputs[0],h.inputs[0]); q=N("ShaderNodeMath"); q.operation="MULTIPLY"; K(h.outputs[0],q.inputs[0]); K(s_.outputs[2],q.inputs[1]); a=N("ShaderNodeMath"); a.operation="MULTIPLY"; K(q.outputs[0],a.inputs[0]); a.inputs[1].default_value=g; em=N("ShaderNodeEmission"); em.inputs[0].default_value=(1.,.20,.035,1); K(a.outputs[0],em.inputs[1]); ad=N("ShaderNodeAddShader"); o=next(n for n in t.nodes if n.type=="OUTPUT_MATERIAL"); K(v.outputs[0],ad.inputs[0]); K(em.outputs[0],ad.inputs[1]); K(ad.outputs[0],o.inputs["Volume"])
class Fire:
    def __new__(c,kind,at=(0,0,0),scale=1.,rot=0.,seed=0,t0=0.,gain=1.,smoke=1.,light=1.,shadow=True,step=None): return Lamp(at,scale,seed,gain,light,shadow) if kind=="lamp" else object.__new__(c)
    def __init__(s,kind,at=(0,0,0),scale=1.,rot=0.,seed=0,t0=0.,gain=1.,smoke=1.,light=1.,shadow=True,step=None):
        s.k=kind; s.M=np.load(f"{DIR}/{kind}/meta.npz"); s.L=s.M["light"]; s.n=len(s.L); s.h=float(s.M["h"]); s.org=s.M["o"]; on,th,_,de,pw=INFO[kind]; s.loop=bool(on); s.seed=seed; s.t0=t0; s.pw=pw*gain*light; s.sc=scale; s.w=Matrix.Translation([float(a) for a in at])@Matrix.Rotation(rot,4,"Z")@Matrix.Scale(scale,4); s.m,s.ng,s.nd=fire_mat(kind,th*scale,de*smoke/scale,gain); s.o=None; s.last=None; s.lamps=[]; q_=GLOW.get(kind); q_ and under(s.m,q_[1]*gain/scale,q_[0]*scale,at[2])
        bpy.context.scene.cycles.volume_step_rate=step or 1.; bpy.context.scene.cycles.volume_max_steps=512; bpy.context.scene.cycles.volume_bounces=max(bpy.context.scene.cycles.volume_bounces,1)
        for j in range(s.L.shape[1]):
            l=bpy.data.objects.new(f"{kind} lamp{j}",bpy.data.lights.new("fire","POINT")); bpy.context.scene.collection.objects.link(l); l.data.color=FIRECOL; l.visible_camera=False; l.data.use_shadow=shadow; dark(l,True); s.lamps.append(l)
    def idx(s,i):          # -> picture of the simulation, second picture, share of the second
        if not s.loop: j=i-int(round(s.t0*24)); return (j if 0<=j<s.n else (s.n-1 if j>=s.n else None)),None,0.
        B=24; m=s.n-B; j=(i+s.seed*37)%m; return (j,None,0.) if j>=B else (j,j+m,1-j/B)          # the last second melts into the first
    def power(s,i):
        a,b,u=s.idx(i); 
        if a is None: return np.zeros_like(s.L[0])
        x=s.L[a].copy(); 
        if b is not None: x=x*(1-u)+s.L[b]*u
        return x
    def tick(s,i,volume=True):
        for l,(x,y,z,p,sz) in zip(s.lamps,s.power(i)): l.location=s.w@Vector((float(x),float(y),float(z))); l.data.energy=float(p)*s.pw*s.sc**3; l.data.shadow_soft_size=max(float(sz)*s.sc*.8,.002)
        a,b,u=s.idx(i); s.clear()
        if a is None or not volume: return
        import openvdb; f,fo,g,go=load(s.k,a)
        if b is not None: f=s.mixin(f,fo,*load(s.k,b)[:2],u); fo=f[1]; f=f[0]; g=s.mixin(g,go,*load(s.k,b)[2:],u); go=g[1]; g=g[0]
        G=[]
        for nm,a_,o_,h_ in(("flame",f,fo,s.h),("smoke",g,go,2*s.h)):
            if a_.max()<=.004: continue          # an empty grid would spoil the bounds of the other
            q=openvdb.FloatGrid(); q.copyFromArray(live(a_),tolerance=0); q.name=nm; q.saveFloatAsHalf=True; p=s.org+(np.array(o_)+.5)*h_; q.transform=openvdb.createLinearTransform([[h_,0,0,0],[0,h_,0,0],[0,0,h_,0],[*[float(x) for x in p],1]]); G.append(q)
        fn=f"/tmp/fire_{os.getpid()}_{id(s)}_{i:04d}.vdb"; openvdb.write(fn,grids=G); s.last=fn; v=bpy.data.volumes.new("fire"); v.filepath=fn; s.o=bpy.data.objects.new("fire "+s.k,v); bpy.context.scene.collection.objects.link(s.o); v.materials.append(s.m); s.o.matrix_world=s.w; s.o.visible_diffuse=False; s.o.visible_shadow=True; dark(s.o)
    @staticmethod
    def mixin(a,ao,b,bo,u):
        lo=np.minimum(ao,bo); hi=np.maximum(ao+np.array(a.shape),bo+np.array(b.shape)); o=np.zeros(hi-lo,np.float32); p=ao-lo; o[p[0]:p[0]+a.shape[0],p[1]:p[1]+a.shape[1],p[2]:p[2]+a.shape[2]]+=a*(1-u); p=bo-lo; o[p[0]:p[0]+b.shape[0],p[1]:p[1]+b.shape[1],p[2]:p[2]+b.shape[2]]+=b*u; return o,lo
    def clear(s):
        if s.o: d=s.o.data; bpy.data.objects.remove(s.o); bpy.data.volumes.remove(d); s.o=None
        if s.last and os.path.exists(s.last): os.remove(s.last)
        s.last=None
    def move(s,at,rot=None,tilt=(0,0)):          # a burning boat on its way
        s.w=Matrix.Translation([float(a) for a in at])@Matrix.Rotation(s.w.to_euler().z if rot is None else rot,4,"Z")@Matrix.Rotation(tilt[0],4,"X")@Matrix.Rotation(tilt[1],4,"Y")@Matrix.Scale(s.sc,4)
        if s.o: s.o.matrix_world=s.w

def vdb(fn,grids):
    import openvdb; G=[]
    for nm,a,h,p in [g for g in grids if g[1].max()>.004]: q=openvdb.FloatGrid(); q.copyFromArray(live(a),tolerance=0); q.name=nm; q.saveFloatAsHalf=True; q.transform=openvdb.createLinearTransform([[h,0,0,0],[0,h,0,0],[0,0,h,0],[*[float(x) for x in p],1]]); G.append(q)
    openvdb.write(fn,grids=G); v=bpy.data.volumes.new("fire"); v.filepath=fn; return v
class Lamp:
    """flame of an oil lamp or candle as a soft skin (a volume of millimetres loses blocks in Cycles): at = foot of the flame on the wick, 42 mm high at scale 1 ; same tick(i) as Fire"""
    def __init__(s,at=(0,0,0),scale=1.,seed=0,gain=1.,light=1.,shadow=True):
        m=bpy.data.materials.get("fire lamp skin")
        if not m:
            q=Mat("fire lamp skin"); q.t.nodes.remove(q.b); u=q.at("u"); fc=q.ma("ABSOLUTE",q.vm("DOT_PRODUCT",q.n("NewGeometry",1),q.n("NewGeometry",4),out=1)); e=q.t.nodes.new("ShaderNodeEmission"); q.link(q.mix(q.ramp(u,.02,.30),(.30,.13,.16),q.mix(q.ramp(u,.55,1.),q.mix(q.ramp(fc,.25,.95),(1.,.34,.035),(1.,.60,.19)),(1.,.27,.022))),e.inputs[0]); q.link(q.ma("MULTIPLY",q.ma("MULTIPLY",q.ramp(u,.0,.34,.10,1.),q.ramp(u,1.05,.55,.30,1.)),q.ma("MULTIPLY_ADD",fc,2.1,.35)),e.inputs[1]); a=q.ma("MULTIPLY",q.ramp(fc,.03,.85),q.ma("MULTIPLY",q.ramp(u,0.,.25,.25,.95),q.ramp(u,1.,.78))); q.out(q.n("MixShader",i_0=a,i_1=q.n("BsdfTransparent"),i_2=e.outputs[0])); m=q.m
        s.sd=seed*37; s.sc=scale; s.n,s.m_=40,24; s.u=np.linspace(0,1,s.n); s.o=mesh("lamp flame",np.zeros((s.n*s.m_,3)),grid(s.n,s.m_,True),m,dict(u=np.repeat(s.u,s.m_))); s.o.visible_diffuse=False; s.o.visible_shadow=False; l=bpy.data.objects.new("lamp light",bpy.data.lights.new("lamp","POINT")); bpy.context.scene.collection.objects.link(l); l.data.color=(1.,.50,.18); l.data.shadow_soft_size=.009*scale; l.data.use_shadow=shadow; l.visible_camera=False; s.l=l; s.e=1.5*gain*light*scale**2; s.move(at); s.tick(0)
    def move(s,at): s.at=np.array(at,float); s.o.location=[float(a) for a in at]
    def tick(s,i,*a,**k):
        i=i+s.sd; w=lambda k,p:math.sin(2*math.pi*k*i/240+p); H=.042*(1+.05*w(5,.3)+.035*w(13,1.)+.03*w(29,2.)-.5*max(0,w(3,2.2+s.sd)-.86)); u=s.u; cx=(.0042*(.6*w(3,.0)+.5*w(9,1.3)+.25*w(23,.4)))*u**1.8+.0005*np.sin(u*9-i*.5)*u; cy=(.0034*(.6*w(5,2.)+.4*w(8,.7)))*u**1.8; R=.0056*1.93*(u+.01)**.58*np.clip(1-u,0,1)**.95; f=np.arange(s.m_)/s.m_*2*np.pi; P=np.stack([cx[:,None]+R[:,None]*np.cos(f),cy[:,None]+R[:,None]*np.sin(f),np.repeat((u*H)[:,None],s.m_,1)],-1)*s.sc; put(s.o,P.reshape(-1,3)); s.l.location=[float(a) for a in s.at+np.array([cx[20],cy[20],H*.5])*s.sc]; s.l.data.energy=s.e*(H/.042)**2*(1+.04*w(41,1.))
class Smoke:
    """threads of incense: kind incense (straight) or incturn (bends from 1.2 s on towards +x) ; column: smoke of a burnt ship, 150 m high, drifts to -x (dens .35, col (.25,.235,.22))"""
    def __init__(s,kind,at=(0,0,0),scale=1.,rot=0.,dens=26.,col=(.82,.86,.95),t0=0.): s.k=kind; z=np.load(f"{DIR}/{kind}/meta.npz"); s.h,s.org,s.n=float(z["h"]),z["o"],len(z["light"]); m=bpy.data.materials.new("mist incense"); m.use_nodes=True; t=m.node_tree; t.nodes.clear(); o=t.nodes.new("ShaderNodeOutputMaterial"); v=t.nodes.new("ShaderNodeVolumePrincipled"); v.inputs["Density Attribute"].default_value="flame"; v.inputs["Density"].default_value=dens/scale; v.inputs["Color"].default_value=(*col,1); v.inputs["Anisotropy"].default_value=.35; t.links.new(v.outputs[0],o.inputs["Volume"]); s.m=m; s.w=Matrix.Translation([float(a) for a in at])@Matrix.Rotation(rot,4,"Z")@Matrix.Scale(scale,4); s.o=None; s.t0=t0
    def tick(s,i):
        if s.o: d=s.o.data; f=d.filepath; bpy.data.objects.remove(s.o); bpy.data.volumes.remove(d); os.path.exists(f) and os.remove(f)
        j=int(np.clip(i-round(s.t0*24),0,s.n-1)); z=np.load(f"{DIR}/{s.k}/f{j:04d}.npz"); a=(z["f"].astype(np.float32)/51)**2; v=vdb(f"/tmp/smk_{os.getpid()}_{id(s)}_{i:04d}.vdb",[("flame",a,s.h,s.org+(z["fo"]+.5)*s.h)]); s.o=bpy.data.objects.new("incense",v); bpy.context.scene.collection.objects.link(s.o); v.materials.append(s.m); s.o.matrix_world=s.w
def far_bake(kind,q=4):          # coarse copy for the fleet: python, no Blender
    import glob; F=sorted(glob.glob(f"{DIR}/{kind}/f*.npz")); M=np.load(f"{DIR}/{kind}/meta.npz"); N=np.array(M["N"]); n=N//q; A=np.zeros((len(F),*n),np.uint8); B=np.zeros_like(A)
    for i,f in enumerate(F):
        z=np.load(f); a=np.zeros(N,np.float32); w=tuple(slice(o,o+k) for o,k in zip(z["fo"],z["f"].shape)); a[w]=z["f"]/51.; b=np.zeros(N//2,np.float32); w=tuple(slice(o,o+k) for o,k in zip(z["so"],z["s"].shape)); b[w]=(z["s"]/85.)**2*2; c=a[:n[0]*q,:n[1]*q,:n[2]*q].reshape(n[0],q,n[1],q,n[2],q).mean((1,3,5)); q2=q//2; d=b[:n[0]*q2,:n[1]*q2,:n[2]*q2].reshape(n[0],q2,n[1],q2,n[2],q2).mean((1,3,5)); A[i]=np.clip(c,0,1)*120; B[i]=np.sqrt(np.clip(d/2,0,1))*120
    os.makedirs(f"{DIR}/far",exist_ok=True); np.savez_compressed(f"{DIR}/far/{kind}.npz",a=A,b=B,h=float(M["h"])*q,o=M["o"],light=M["light"]); print("FAR",kind,A.shape,round(os.path.getsize(f"{DIR}/far/{kind}.npz")/1e6),"MB")
class FarFires:
    """the burning fleet: many coarse volumes that share a few data. L = list of dict(kind=bigA|bigB|fireboat, at, rot, scale, seed, t0 (catches fire), grow (s))"""
    def __init__(s,L,phases=4,gain=1.,light=1.,smoke=.75,glow=.16):
        s.L=L; s.ph=phases; s.D={}; s.O=[]; s.V=[]; s.M={}
        for k in {q["kind"] for q in L}: z=np.load(f"{DIR}/far/{k}.npz"); s.D[k]={n:z[n] for n in z.files}; m,_,_=fire_mat(k+"_far",INFO[k][1]*.8,INFO[k][3]*smoke,gain); s.M[k]=m; under(m,glow)
        for q in L: o=None; l=bpy.data.objects.new("far lamp",bpy.data.lights.new("far","POINT")); bpy.context.scene.collection.objects.link(l); l.data.color=FIRECOL; l.visible_camera=False; dark(l,True); c,d=math.cos(q.get("rot",0)),math.sin(q.get("rot",0)); k=q.get("scale",1.); l.location=(q["at"][0]-4*c*k,q["at"][1]-4*d*k,q["at"][2]+9*k if q["kind"]!="fireboat" else q["at"][2]+4*k); l.data.shadow_soft_size=3.5*k; l.data.energy=0; s.O.append([q,None,l])
        s.gl=light
    def tick(s,i):
        for r in s.O:
            if r[1]: bpy.data.objects.remove(r[1]); r[1]=None
        for v in s.V: f=v.filepath; bpy.data.volumes.remove(v); os.path.exists(f) and os.remove(f)
        s.V=[]; C={}
        for r in s.O:
            q=r[0]; k=q["kind"]; D=s.D[k]; n=len(D["a"]); a=(i/24-q.get("t0",-99.)); r[2].data.energy=0
            if a<0: continue
            p=q.get("seed",0)%s.ph; j=min(int(i-round(q.get("t0",0)*24)),n-1) if k=="fireboat" else None
            if j is None: m=n-24; e=(i+p*(m//s.ph)+q.get("seed",0)*0)%m; key=(k,p)
            else: key=(k,-1-j)
            if key not in C:
                A=lambda nm:(D[nm][j] if j is not None else (D[nm][e]*(e/24)+D[nm][e+m]*(1-e/24) if e<24 else D[nm][e])).astype(np.float32)/120; fl,sm=A("a"),A("b")**2*2; h=float(D["h"]); v=vdb(f"/tmp/far_{os.getpid()}_{i:04d}_{k}_{key[1]}.vdb",[("flame",fl,h,D["o"]+h/2),("smoke",sm,h,D["o"]+h/2)]); v.materials.append(s.M[k]); s.V.append(v); C[key]=(v,float((D["light"][j if j is not None else e][:,3]).sum()))
            v,pw=C[key]; g=float(S_(a/q.get("grow",1.6))) if q.get("t0") is not None else 1.; o=bpy.data.objects.new("far fire",v); bpy.context.scene.collection.objects.link(o); c=q.get("scale",1.); o.matrix_world=Matrix.Translation([float(x) for x in q["at"]])@Matrix.Rotation(q.get("rot",0.),4,"Z")@Matrix.Diagonal((c*(.35+.65*g),c*(.6+.4*g),c*(.12+.88*g),1)); o.visible_diffuse=False; dark(o); r[1]=o; fk=1+.16*math.sin(i*.9+q.get("seed",0)*2.1)+.10*math.sin(i*2.3+q.get("seed",0)); r[2].data.energy=pw*INFO[k][4]*s.gl*g*c**3*fk
class Embers:
    """sparks in the wind. box=((x0,x1),(y0,y1),(z0,z1)) where they are born, wind m/s, n alive at a time ; t on=(from,to) s"""
    def __init__(s,box,wind=(-5,5,0),n=900,up=4.,life=(1.2,4.),size=.006,gain=1.,seed=0,on=(-99,99),turb=1.6):
        r=np.random.default_rng(seed); s.n=n; s.b=np.array(box,float); s.w=np.array(wind,float); s.L=r.uniform(*life,n)*r.uniform(.5,1,n); s.T=s.L*1.0+r.uniform(0,.4,n); s.ph=r.uniform(0,1,n); s.r=r; s.seed=seed; s.up=up*r.gamma(4,.25,n); s.sz=size*r.gamma(3,.33,n); s.f=r.uniform(2,7,(n,3)); s.a=r.uniform(0,6.28,(n,3)); s.tb=turb*r.uniform(.5,1.5,(n,1)); s.on=on; m=Mat("ember"); m.t.nodes.remove(m.b); e=m.t.nodes.new("ShaderNodeEmission"); h=m.at("glowing"); m.link(m.mix(m.ramp(h,.1,.9),(1.,.09,.010),(1.,.42,.10)),e.inputs[0]); m.link(m.ma("MULTIPLY",m.ma("POWER",h,1.6),14.*gain),e.inputs[1]); uq=m.at('q',1); ra=m.ma('SQRT',m.ma('ADD',m.ma('POWER',m.n('SeparateXYZ',0,i_Vector=uq),2.),m.ma('POWER',m.n('SeparateXYZ',1,i_Vector=uq),2.))); al=m.ma('MULTIPLY',m.ramp(ra,1.,.35),m.ramp(h,.015,.10)); m.out(m.n('MixShader',i_0=al,i_1=m.n('BsdfTransparent'),i_2=e.outputs[0])); s.o=mesh("embers",np.zeros((4*n,3)),np.arange(4*n).reshape(-1,4),m,dict(glowing=np.zeros(4*n),q=np.tile([[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0.]],(n,1))),None,0,smooth=False); s.o.visible_shadow=False; s.o.visible_diffuse=False
    def tick(s,t):
        c=(t/s.T+s.ph); k=np.floor(c); ag=(c-k)*s.T; q=np.random.default_rng(abs(hash((s.seed,7)))%2**31); g=lambda j:np.modf(np.abs(np.sin((k+1)*12.9898*(j+1)+s.ph*78.233*(j+2))*43758.5453))[0]; p0=s.b[:,0]+(s.b[:,1]-s.b[:,0])*np.stack([g(0),g(1),g(2)],1); born=t-ag; al=(ag<s.L)&(born>s.on[0])&(born<s.on[1])
        def X(a): a=np.maximum(a,0)[:,None]; d=(1-np.exp(-a*2.2))/2.2; return p0+s.w*(a-d)+np.array([0,0,1.])*s.up[:,None]*(a*.55+d*.45)+s.tb*.22*np.sin(s.f*a+s.a)*np.minimum(a*1.5,1.6)+s.tb*.05*np.sin(s.f*3.1*a+s.a*2)
        p,q2=X(ag),X(ag-.021); h=np.where(al,np.clip(1-ag/s.L,0,1)**.7*(.72+.28*np.sin(t*31*s.ph+s.a[:,0]*9)),0); cam=bpy.context.scene.camera; c_=np.array(cam.matrix_world.translation) if cam else np.array([0,-50,3.]); r=s.sz*(.5+.5*h); d=np.linalg.norm(p-c_,axis=1); px=d*(cam.data.sensor_width/cam.data.lens if cam else 1.)/bpy.context.scene.render.resolution_x; f_=np.minimum(r/(px*.8),1.)**1.5; r=np.maximum(r,px*.8); ax=p-q2; l=np.linalg.norm(ax,axis=1,keepdims=True)+1e-9; u=ax/l; sd=un(np.cross(u,c_-p))*r[:,None]; e=u*r[:,None]; P=np.stack([q2-sd-e,q2+sd-e,p+sd+e,p-sd+e],1); P[~al]=[0,0,-900]
        put(s.o,P.reshape(-1,3)); s.o.data.attributes["glowing"].data.foreach_set("value",np.repeat(h*f_,4).astype(np.float32))
class MistVol:
    """drifting mist as a real volume in a box: at = middle of its foot, size"""
    def __init__(s,at,size=(60,60,4.),dens=.05,wind=(-.5,.5),col=(.9,.94,1.),scale=.22,soft=.5):
        m=Mat("mist volume"); t=m.t; t.nodes.remove(m.b); P=m.n("NewGeometry",0); s.off=t.nodes.new("ShaderNodeCombineXYZ"); q=m.vm("MULTIPLY",m.vm("ADD",P,s.off.outputs[0]),(1.,1.,1.9)); n=m.noise(q,scale,5.,.58,0,.5); l=m.vm("SUBTRACT",P,(float(at[0]),float(at[1]),float(at[2]))); x,y,z=[m.n("SeparateXYZ",k,i_Vector=l) for k in range(3)]; ed=lambda a,h:m.ramp(m.ma("ABSOLUTE",a),h/2,h/2*.55); f=m.ma("MULTIPLY",m.ma("MULTIPLY",ed(x,size[0]),ed(y,size[1])),m.ma("EXPONENT",m.ma("DIVIDE",m.ma("MULTIPLY",z,-1.),size[2]*.33))); d=m.ma("MULTIPLY",m.ma("MULTIPLY",m.ramp(n,.5-.18*soft-.02,.5+.30*soft),f),dens); v=t.nodes.new("ShaderNodeVolumePrincipled"); m.link(d,v.inputs["Density"]); v.inputs["Color"].default_value=(*col,1); v.inputs["Anisotropy"].default_value=.3; t.links.new(v.outputs[0],m.o.inputs["Volume"]); a=np.array(at,float); h=np.array(size)/2; V=np.array([[a[0]+i*h[0],a[1]+j*h[1],a[2]+(k+1)*h[2]] for i in(-1,1) for j in(-1,1) for k in(-1,1)]); s.o=mesh("mist box",V,[[0,1,3,2],[4,6,7,5],[0,4,5,1],[2,3,7,6],[0,2,6,4],[1,5,7,3]],m,smooth=False); s.w=wind; bpy.context.scene.cycles.volume_max_steps=512; s.o.visible_shadow=False
    def tick(s,t): s.off.inputs[0].default_value=-s.w[0]*t; s.off.inputs[1].default_value=-s.w[1]*t; s.off.inputs[2].default_value=-.06*t

class Burn:
    """lets a sail or a deck of yours burn in step with Fire("sail") / Fire("planks"): a hole with a glowing edge eats its way (hole=True) or the boards turn to coal with embers. o = mesh object; M = matrix of the fire (world), t0 as given to the Fire. tick(t)"""
    def __init__(s,o,kind="sail",M=None,t0=0.,hole=None,hot=3.):
        import fkinds; hole=kind=="sail" if hole is None else hole; s.t0=t0; W=np.array(o.matrix_world); V=np.empty(len(o.data.vertices)*3); o.data.vertices.foreach_get("co",V); V=V.reshape(-1,3)@W[:3,:3].T+W[:3,3]; I=np.linalg.inv(np.array(M)) if M is not None else np.eye(4); V=V@I[:3,:3].T+I[:3,3]; b=fkinds.sailtime(V[:,0],V[:,2]) if kind=="sail" else fkinds.plankstime(V[:,0],V[:,1]); "burn" in o.data.attributes or attr(o.data,"burn",b); s.T=[]
        for k,sl in enumerate(o.material_slots):
            m=sl.material.copy(); sl.material=m; t=m.node_tree; N=t.nodes.new; K=t.links.new; out=next(n for n in t.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output); l=out.inputs["Surface"].links[0].from_socket
            def ma(op,*a):
                q=N("ShaderNodeMath"); q.operation=op
                for i,x in enumerate(a): K(x,q.inputs[i]) if hasattr(x,"links") else setattr(q.inputs[i],"default_value",x)
                return q.outputs[0]
            def rp(x,a,b): q=N("ShaderNodeMapRange"); q.interpolation_type="SMOOTHSTEP"; K(x,q.inputs[0]); q.inputs[1].default_value=a; q.inputs[2].default_value=b; return q.outputs[0]
            def mx(f,a,b): q=N("ShaderNodeMixShader"); K(f,q.inputs[0]); K(a,q.inputs[1]); K(b,q.inputs[2]); return q.outputs[0]
            g=N("ShaderNodeNewGeometry"); ns=N("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value=6.; ns.inputs["Detail"].default_value=6.; K(g.outputs["Position"],ns.inputs["Vector"]); at=N("ShaderNodeAttribute"); at.attribute_name="burn"; T=N("ShaderNodeValue"); s.T.append(T.outputs[0]); d=ma("SUBTRACT",ma("ADD",at.outputs[2],ma("MULTIPLY",ma("SUBTRACT",ns.outputs[0],.5),.5)),T.outputs[0]); co=N("ShaderNodeBsdfDiffuse"); co.inputs[0].default_value=(.007,.006,.005,1); e=N("ShaderNodeEmission"); e.inputs[0].default_value=(1.,.17,.02,1); n2=N("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value=34.; n2.inputs["Detail"].default_value=4.; K(g.outputs["Position"],n2.inputs["Vector"]); gl=ma("MULTIPLY",rp(d,.12,-.02),rp(n2.outputs[0],.40 if hole else .55,.68 if hole else .74)); gl=gl if hole else ma("MULTIPLY",gl,rp(d,-hot*1.6,-hot*.3)); K(ma("MULTIPLY",gl,14. if hole else 2.2),e.inputs[1]); ad=N("ShaderNodeAddShader"); K(co.outputs[0],ad.inputs[0]); K(e.outputs[0],ad.inputs[1]); c=mx(rp(d,.0,.7),ad.outputs[0],l)
            if hole: tr=N("ShaderNodeBsdfTransparent"); c=mx(ma("GREATER_THAN",d,0.),tr.outputs[0],c)
            K(c,out.inputs["Surface"])
        s.tick(-1.)
    def tick(s,t): [setattr(q,"default_value",t-s.t0) for q in s.T]
