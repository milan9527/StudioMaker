"""blender -b -P shots.py -- SHOT MODE [a b]   MODE: still:f1,f2  or full (frames a..b)"""
import sys,os,json; sys.path.insert(0,"/tmp/y/bl"); import bpy,math
from mathutils import Vector as V, Quaternion
A=sys.argv[sys.argv.index("--")+1:]; ID=A[0]; MODE=A[1]
FPS=24
# light: name -> sky args + exposure + haze (colour, start, depth, amount)
L=dict(
 morning=dict(sky=dict(sun_el=24,sun_az=128,strength=.62,sun=4.3,hdri="kloofendal_48d_partly_cloudy_puresky",rot=40,col=(1,.84,.64)),exp=-.10,haze=((.52,.60,.70),40,900,.50)),
 noon=dict(sky=dict(sun_el=46,sun_az=205,strength=.62,sun=4.4,hdri="kloofendal_48d_partly_cloudy_puresky",rot=0,col=(1,.93,.80)),exp=-.18,haze=((.50,.60,.72),40,900,.46)),
 late=dict(sky=dict(sun_el=21,sun_az=236,strength=.55,sun=4.8,hdri="kloofendal_48d_partly_cloudy_puresky",rot=120,col=(1,.74,.46)),exp=.10,haze=((.62,.60,.58),35,800,.50)),
 back=dict(sky=dict(sun_el=24,sun_az=38,strength=.50,sun=5.2,hdri="kloofendal_48d_partly_cloudy_puresky",rot=200,col=(1,.80,.55)),exp=.60,haze=((.66,.62,.56),25,700,.52)),
 headL=dict(sky=dict(sun_el=30,sun_az=138,strength=.75,sun=4.2,hdri="kloofendal_48d_partly_cloudy_puresky",rot=40,col=(1,.86,.66)),exp=.0,haze=((.52,.60,.70),40,900,.50)),
 headR=dict(sky=dict(sun_el=30,sun_az=228,strength=.75,sun=4.2,hdri="kloofendal_48d_partly_cloudy_puresky",rot=120,col=(1,.84,.62)),exp=.0,haze=((.52,.60,.70),40,900,.50)),
 rake=dict(sky=dict(sun_el=36,sun_az=209,strength=.42,sun=5.2,hdri="kloofendal_48d_partly_cloudy_puresky",rot=120,col=(1,.80,.55)),exp=.05,haze=((.62,.60,.58),35,800,.50)),
 dawn=dict(sky=dict(sun_el=13,sun_az=112,strength=.55,sun=4.6,hdri="kloofendal_48d_partly_cloudy_puresky",rot=60,col=(1,.70,.42)),exp=.20,haze=((.60,.60,.62),60,1000,.55)),
 dusk=dict(sky=dict(sun_el=7,sun_az=250,strength=.50,sun=2.6,hdri="belfast_sunset_puresky",rot=0,col=(1,.55,.32)),exp=.1,haze=((.62,.60,.58),35,800,.50)))
Z=[json.loads(l) for l in open("/tmp/y/pos.json")][0] if os.path.exists("/tmp/y/pos.json") else []
P={z[0]:(V(z[4]),V(z[5]),z[6],z[3]) for z in Z}; ORDER="rat ox tiger rabbit dragon snake horse goat monkey rooster dog pig".split()
def K(t,p,q,lens=35,f=0,focus=None): return dict(t=t,p=p,q=q,lens=lens,f=f,focus=focus)
S=dict(
 s01=("dsf","late",6.0,[K(0,(0,-60.4,18.95),"plate",37.7),K(.30,(0,-60.4,18.95),"plate",37.7),K(1,(0,-44,13.5),"plate",37.7)]),
 s02=("dsf","late",7.0,[K(0,(31,-46,23),(3,-5,3),30),K(.5,(16.5,-37,11.5),(2,-5,4.4),30),K(1,(1.2,-24.5,3.7),(0,-4,4.6),30)]),
 s03=("dsf","back",6.0,[K(0,(-7.4,-13.9,1.45),(-.8,-6.6,2.1),28),K(1,(1.9,-13.6,1.7),(.1,-6.0,2.7),30)]),
 s04=("dsf","back",4.2,[K(0,(3.9,-10.9,1.45),(2.0,-8.0,1.5),42,3.2),K(1,(2.2,-11.0,1.75),(1.75,-7.9,1.6),42,3.2)]),
 s05=("dsf","late",6.5,[K(0,(-2.6,-8.6,2.9),(0,-.2,4.0),30),K(.5,(-1.5,-8.2,5.6),(0,-.2,6.8),30),K(1,(1.0,-8.0,8.9),(0,-.2,10.0),32)]),
 s06=("dsf","late",5.5,[K(0,(6.4,-20.5,2.0),(15.3,-13.5,4.6),28),K(1,(9.4,-24.0,8.6),(15.4,-13.5,8.2),30)]),
 s07=("dsf","rake",8.2,[K(0,(-1.75,16.0,6.3),(-2.95,18.75,6.45),45,3.5),K(.52,(-1.5,15.9,8.3),(-2.9,18.8,8.6),45,3.5),K(1,(-.5,14.2,12.4),(0,19.3,12.9),40,4)]),
 s08=("dsf","late",6.0,[K(0,(-10.5,12.5,12.5),(-1,24,16.2),36),K(1,(-19,3,19),(1.5,24,13.2),36)]),
 s09=("hyt","morning",6.5,[K(0,(0,-23,1.7),(0,10,4.2),30),K(1,(0,-11.5,6.2),(0,16,4.6),30)]),
 s11=("hyt","morning",5.0,[K(0,(6.6,.2,2.75),(6.1,9.5,2.55),36),K(1,(4.7,2.6,2.65),(5.2,12.0,2.5),40)]),
 s12=("hyt","noon",6.5,[K(0,(0,-4.2,3.3),(0,12,3.4),26),K(1,(0,-17,10.5),(0,14,4.0),28)]),
 s13=("fh","dawn",7.0,[K(0,(-52,-80,34),(2,20,4),35),K(.5,(-32,-66,18),(0,14,6),34),K(1,(-14,-52,6.5),(0,8,7.0),32)]),
 s14=("fh","dawn",5.4,[K(0,(13.5,.5,7.4),(3.5,9.0,10.6),27),K(1,(4.5,-1.0,8.6),(-3.5,9.0,11.0),27)]),
 s15=("dsf","dusk",5.0,[K(0,(0,3.6,12.0),"front",34),K(.66,(0,9.7,13.3),"front",34),K(1,(0,9.7,13.3),"front",34)]))
def face(n,k):
    """A slow move past one head, seen from the side it turns to, the light raking over it."""
    c,f,hh,s=P[n]; side=V((-f.y,f.x,0)); a=CA.get(n,.62*(1 if k%2 else -1)); r=CR.get(n,3.1*hh+.35); dz=CZ.get(n,0.)
    e=lambda q,rr,z:tuple(c+f*(rr*math.cos(q))+side*(rr*math.sin(q))+V((0,0,z))); t=tuple(c+f*.05+V((0,0,dz-.02))); return [K(0,e(a*1.25,r*1.05,dz-.03),t,60,3.5),K(1,e(a*.75,r*.93,dz+.07),t,60,3.5)]
CZ={};CA=dict(monkey=.62,ox=-.62,rat=.62);CD={};CR={}
if os.path.exists("/tmp/y/bl/heads.py"): exec(open("/tmp/y/bl/heads.py").read())
for i,n in enumerate(ORDER):
    if n in P: S["z%02d"%(i+1)]=("hyt","headL" if P[n][3]<0 else "headR",1.75,face(n,i))
sc,lt,DUR,keys=S[ID]; DUR=float(os.environ.get("DUR",DUR)); NF=round(DUR*FPS)
bpy.ops.wm.open_mainfile(filepath=f"/tmp/y/{sc}.blend")
from yk import *; from ym import *; from shoot import *
scn=bpy.context.scene; lt=L[lt]; sky(**lt["sky"]); cam=camera((0,0,0),(0,1,0)); c=cam.data; cam.rotation_mode="QUATERNION"
def lerp(a,b,t): return tuple(x+(y-x)*t for x,y in zip(a,b)) if hasattr(a,"__len__") else a+(b-a)*t
def ease(t): return t*t*(3-2*t)*.6+t*.4
def at_(t):
    u=ease(t); ks=keys
    if len(ks)==2 or isinstance(ks[0]["q"],str):
        for a,b in zip(ks,ks[1:]):
            if u<=b["t"] or b is ks[-1]: w=max(0,min(1,(u-a["t"])/(b["t"]-a["t"]))); w=w*w*(3-2*w) if len(ks)>2 else w; return {k:(lerp(a[k],b[k],w) if not isinstance(a[k],str) and a[k] is not None else a[k]) for k in("p","q","lens","f")}
    tt=[k["t"] for k in ks]; tup=lambda v:v if hasattr(v,"__len__") else (v,)
    if ID in("s02","s13"): m=tt[1]; q=lambda k:tuple(x*((u-m)*(u-1)/m)+y*(u*(u-1)/(m*(m-1)))+z*(u*(u-m)/(1-m)) for x,y,z in zip(*[tup(v[k]) for v in ks]))
    else:                              # monotone cubic: never leaves the range between two keys
        n_=0 if u<=tt[1] else 1; h0,h1=tt[1]-tt[0],tt[2]-tt[1]
        def one(x,y,z):
            d0,d1=(y-x)/h0,(z-y)/h1; sl=0 if d0*d1<=0 else 2*d0*d1/(d0+d1); A,B,s0,s1,h_=(x,y,d0*1.3 if 0 else d0,sl,h0) if n_==0 else (y,z,sl,d1,h1); w=(u-tt[n_])/h_; return A*(2*w**3-3*w*w+1)+s0*h_*(w**3-2*w*w+w)+B*(3*w*w-2*w**3)+s1*h_*(w**3-w*w)
        q=lambda k:tuple(one(*r) for r in zip(*[tup(v[k]) for v in ks]))
    return dict(p=q("p"),q=q("q"),lens=q("lens")[0],f=ks[0]["f"])
if keys[0]["f"]: c.dof.use_dof=True
for i in range(NF):
    fr=i+1; k=at_(i/max(1,NF-1)); cam.location=k["p"]
    if k["q"]=="plate": cam.rotation_quaternion=Quaternion((1,0,0),math.radians(90)); y=k["p"][1]; w=(y+60.4)/16.4; c.shift_y=-.2287+.10*w
    elif k["q"]=="front": cam.rotation_quaternion=Quaternion((1,0,0),math.radians(90)); c.shift_y=0
    else: cam.rotation_quaternion=(V(k["q"])-V(k["p"])).to_track_quat("-Z","Y")
    c.lens=k["lens"]
    if k["f"]: c.dof.aperture_fstop=k["f"]; c.dof.focus_distance=(V(k["q"])-V(k["p"])).length-.12; c.dof.keyframe_insert("focus_distance",frame=fr)
    cam.keyframe_insert("location",frame=fr); cam.keyframe_insert("rotation_quaternion",frame=fr); c.keyframe_insert("lens",frame=fr); c.keyframe_insert("shift_y",frame=fr)
# when each spout of the twelve starts, in seconds of this shot
for i,n in enumerate(ORDER):
    o=bpy.data.objects.get("spout_"+n)
    if not o: continue
    co=[x for x in bpy.data.objects if x.name.startswith("core_spout_"+n)]; on=dict(s11=.33*i-.3,s12=.5).get(ID,-900. if ID[0]=="z" and i==int(ID[1:])-1 else None)
    if on is None: [setattr(x,"hide_render",True) for x in [o]+co]; continue
    a=o.data.attributes["on"]; b=[0.]*len(a.data); a.data.foreach_get("value",b); a.data.foreach_set("value",[on+(x+900) for x in b])
    if on>-100:
        for x in co:
            for f,hd in((1,on>-.6),(max(2,round((on+.62)*FPS)),False)): x.hide_render=hd; x.keyframe_insert("hide_render",frame=f)
if ID=="s15":
    for o in bpy.data.objects:
        if o.users_collection and o.users_collection[0].name in("hunt","tower","topiary"): pass
def comp(h):
    """Aerial perspective from the depth pass; bloom."""
    col_,near,depth,amt=h; vl=scn.view_layers[0]; vl.use_pass_mist=True; vl.use_pass_z=True; scn.world.mist_settings.start=near; scn.world.mist_settings.depth=depth; scn.world.mist_settings.falloff="QUADRATIC"; scn.use_nodes=True; t=scn.node_tree; t.nodes.clear(); N=t.nodes.new; k=t.links.new; r=N("CompositorNodeRLayers"); lim=N("CompositorNodeMath"); lim.operation="LESS_THAN"; k(r.outputs["Depth"],lim.inputs[0]); lim.inputs[1].default_value=9000; m=N("CompositorNodeMath"); m.operation="MULTIPLY"; k(r.outputs["Mist"],m.inputs[0]); k(lim.outputs[0],m.inputs[1]); m2=N("CompositorNodeMath"); m2.operation="MULTIPLY"; k(m.outputs[0],m2.inputs[0]); m2.inputs[1].default_value=amt; x=N("CompositorNodeMixRGB"); k(m2.outputs[0],x.inputs[0]); k(r.outputs["Image"],x.inputs[1]); x.inputs[2].default_value=(*[q*.75 for q in col_],1); g=N("CompositorNodeGlare"); g.glare_type="BLOOM"
    try: g.inputs["Threshold"].default_value=1.3; g.inputs["Strength"].default_value=.22; g.inputs["Size"].default_value=.5
    except Exception as e: print("glare",e)
    k(x.outputs[0],g.inputs[0]); o=N("CompositorNodeComposite"); k(g.outputs[0],o.inputs[0])
if __name__=="__main__":
    out=f"/tmp/y/f_{ID}"; os.makedirs(out,exist_ok=True); full=MODE=="full"
    setup(1920 if full else 960,1080 if full else 540,72 if full else 40,exp=lt["exp"],mb=full); scn.render.fps=24; comp(lt["haze"]); scn.render.compositor_device="GPU"
    if full:
        a,b=int(A[2]),min(int(A[3]),NF); step=1
        for f in range(a,b+1):
            p=f"{out}/{f:04d}.jpg"
            if not os.path.exists(p): still(p[:-4]+".tmp.jpg",f); os.replace(p[:-4]+".tmp.jpg",p)
        print("FULLDONE",ID)
    else:
        for q in MODE.split(":")[1].split(","): f=max(1,round(float(q)*NF)); still(f"/tmp/y/pv/{ID}_{int(float(q)*100):03d}.jpg",f)
