"""crowd.py : soldiers. c=Crowd([Z(type='s1',clip='march0',phase=.3,at=(x,y,z),h=deg,spear=1,loop=0,walk=1),..],parent=None) ; c.tick(t).  Same type+clip+phase share one mesh."""
import bpy,math,numpy as np; from bk import *
_D={}
def data(w): 
    if w not in _D: _D[w]=dict(np.load(f"crowd/{w}.npz"))
    return _D[w]
def cmat():
    m=bpy.data.materials.get("soldier") 
    if m: return m
    M=Mat("soldier",Specular_IOR_Level=.4); P=M.at("rest",1); c=M.at("col",1); n=M.noise(P,60.,5.); n2=M.noise(P,9.,3.); c=M.mix(M.ma("MULTIPLY",M.ramp(n,.35,.7),.45),c,M.mix(1.,c,(.45,.42,.38),"MULTIPLY")); c=M.mix(M.ma("MULTIPLY",M.ramp(n2,.5,.8),.35),c,(.05,.040,.030)); M.set("Base Color",c); M.set("Metallic",M.at("met")); M.set("Roughness",M.ma("ADD",M.at("rou"),M.ma("MULTIPLY",M.ma("SUBTRACT",n,.5),.3))); M.set("Normal",M.bump(n,.0012,.5)); return M.m
def spear(L=3.0,wu=False):
    me=bpy.data.meshes.get(f"cspear{L}{wu}")
    if me: return me
    k=10; f=np.arange(k)/k*2*np.pi; pr=[(-1.35,.0),(-1.35,.014),(L-1.5,.012),(L-1.5,.017),(L-1.42,.017),(L-1.41,.010),(L-1.36,.030),(L-1.22,.022),(L-1.06,.001)]; V=np.array([[(r*np.cos(a)*(1 if r<.018 or z<L-1.4 else .9),r*np.sin(a)*(1. if z<L-1.4 else .22),z) for a in f] for z,r in pr]).reshape(-1,3); F=grid(len(pr),k,True); wood=Mat("spear shaft",Roughness=.6); wood.set("Base Color",wood.mix(wood.noise(wood.at("rest",1),30.,4.),(.06,.022,.012),(.11,.045,.022))); iron=Mat("spear head",Metallic=.95,Roughness=.35,Base_Color=(.33,.33,.34)); o=mesh(f"cspear{L}{wu}",V,F,[wood,iron],dict(rest=V)); mi=np.zeros(len(F),np.int32); mi[3*k:]=1; o.data.polygons.foreach_set("material_index",mi); u=np.linspace(0,1,7); r=np.random.default_rng(1); n=90; a=r.uniform(0,6.28,n); X=np.stack([np.cos(a)[:,None]*(.016+.045*np.sin(u*2)),np.sin(a)[:,None]*(.016+.045*np.sin(u*2)),L-1.44-.17*u[None]**1.3*r.uniform(.7,1.1,(n,1))],-1); tu=Mat("spear tassel",Base_Color=(.22,.016,.012),Roughness=.6); W_=np.concatenate([X[:,:,:]+[0.0012,0,0],X[:,::-1,:]-[0.0012,0,0]],1).reshape(-1,3); q=np.array([[i,i+1,12-i,13-i] for i in range(6)]); t=mesh("tas",W_,(q[None]+np.arange(n)[:,None,None]*14).reshape(-1,4),tu); bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); t.select_set(True); bpy.context.view_layer.objects.active=o; bpy.ops.object.join(); me=o.data; bpy.data.objects.remove(o); return me
class Crowd:
    def __init__(s,L,parent=None,fps=24):
        s.C=np.load("crowd/clips.npz"); s.g={}; s.L=L; s.m=cmat(); s.fps=fps
        for i,q in enumerate(L):
            k=(q["type"],q["clip"],round(q.get("phase",0.),2)); g=s.g.get(k)
            if g is None:
                d=data(q["type"]); o=mesh(f"man {k}",d["V"].astype(float),d["F"],s.m,dict(col=d["C"],met=d["M"],rou=d["R"],rest=d["V"].astype(float)),smooth=True); o.hide_render=True; o.hide_viewport=True; g=s.g[k]=dict(o=o,d=d,I=[],q=q); 
            e=bpy.data.objects.new(f"soldier{i}",g["o"].data); bpy.context.scene.collection.objects.link(e); e.parent=parent; x=dict(e=e,q=q); g["I"].append(x)
            if q.get("spear"): sp=bpy.data.objects.new(f"spear{i}",spear(q.get("sl",3.0),q["type"] in("s3","s4"))); bpy.context.scene.collection.objects.link(sp); sp.parent=parent; x["sp"]=sp
    def tick(s,t):
        for (w,c,ph),g in s.g.items():
            q=g["q"]; G=s.C[c]; N=len(G); rt=s.C[c+"|root"]; hd=s.C[c+"|hand"]; f=max((t*q.get("rate",1.)+ph),0.)*s.fps; i=int(f); u=f-i
            if q.get("loop",1): i0=i%(2*(N-1)); i0=i0 if i0<N else 2*(N-1)-i0          # there and back, without a jump
            else: i0=min(i,N-1)
            M=G[i0].astype(float)@g["d"]["inv"]; M=M.copy(); d=g["d"]; V=d["V"]; I,W=d["I"],d["W"]; X=np.zeros((len(V),3))
            for a in range(4): A=M[I[:,a]]; X+=(np.einsum("nij,nj->ni",A[:,:3,:3],V)+A[:,:3,3])*W[:,a:a+1]
            if not q.get("walk",0): X-=(rt[i0]-rt[0])*[1,1,0]; h_=hd[i0]-(rt[i0]-rt[0])*[1,1,0]
            else: h_=hd[i0]
            put(g["o"],X)
            for x in g["I"]:
                p=x["q"]; at=p["at"](t) if callable(p["at"]) else p["at"]; x["e"].location=at; r=math.radians(p.get("h",0)); x["e"].rotation_euler=(0,0,r); sc=p.get("size",1.); x["e"].scale=(sc,)*3
                if "sp" in x: c_,s_=math.cos(r),math.sin(r); hh=h_*sc; x["sp"].location=(at[0]+hh[0]*c_-hh[1]*s_,at[1]+hh[0]*s_+hh[1]*c_,at[2]+hh[2]); x["sp"].rotation_euler=(p.get("lean",.03)*math.sin(i0*.05+ph*9),.02+p.get("tip",0.),r)
