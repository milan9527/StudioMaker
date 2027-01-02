"""bk.py : small kit for Blender: render set-up, node helper, meshes, curves, lamps, camera"""
import bpy,math,numpy as np,os; from mathutils import Vector,Matrix
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); un=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
def start(W,H,smp,thr=.02):
    bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; s.render.engine="CYCLES"; c=bpy.context.preferences.addons["cycles"].preferences; c.compute_device_type="OPTIX"; c.get_devices(); [setattr(d,"use",d.type=="OPTIX") for d in c.devices]; k=s.cycles; k.device="GPU"; k.samples=smp; k.use_adaptive_sampling=True; k.adaptive_threshold=thr; k.use_denoising=True; k.denoiser="OPENIMAGEDENOISE"; k.denoising_use_gpu=True; k.denoising_input_passes="RGB_ALBEDO_NORMAL"; k.denoising_prefilter="ACCURATE"; k.max_bounces=12; k.diffuse_bounces=3; k.glossy_bounces=4; k.transmission_bounces=8; k.transparent_max_bounces=48; k.caustics_reflective=k.caustics_refractive=False; k.sample_clamp_indirect=4; k.sample_clamp_direct=0; r=s.render; r.resolution_x,r.resolution_y=W,H; r.use_persistent_data=True; r.image_settings.file_format="PNG"; s.view_settings.view_transform="AgX"; s.cycles_curves.shape="THICK"
    try: s.view_settings.look="AgX - Medium High Contrast"
    except Exception as e: print("look",e)
    return s
class Mat:
    def __init__(t,n,**kw): t.m=bpy.data.materials.new(n); t.m.use_nodes=True; t.t=t.m.node_tree; t.b=t.t.nodes["Principled BSDF"]; t.o=t.t.nodes["Material Output"]; [t.set(a.replace("_"," "),x) for a,x in kw.items()]
    def link(t,a,b): t.t.links.new(a,b)
    def set(t,a,x):
        i=t.b.inputs[a]
        if hasattr(x,"links"): t.link(x,i)
        else: i.default_value=(*x,1) if isinstance(x,(tuple,list,np.ndarray)) and len(x)==3 and len(i.default_value)==4 else x
    def n(t,k_,out=0,**kw):
        q=t.t.nodes.new("ShaderNode"+k_)
        for a,x in kw.items():
            if not a.startswith("i_"): setattr(q,a,x)
        for a,x in kw.items():
            if a.startswith("i_"):
                i=q.inputs[int(a[2:])] if a[2:].isdigit() else q.inputs[a[2:].replace("_"," ")]
                if hasattr(x,"links"): t.link(x,i)
                else: i.default_value=(*x,1) if isinstance(x,(tuple,list)) and len(x)==3 and hasattr(i.default_value,"__len__") and len(i.default_value)==4 else x
        return q.outputs[out]
    def at(t,n,o=2): return t.n("Attribute",o,attribute_name=n)          # 2 = number, 1 = vector, 0 = colour
    def ma(t,op,*a,clamp=False): return t.n("Math",operation=op,use_clamp=clamp,**{f"i_{i}":x for i,x in enumerate(a)})
    def vm(t,op,*a,out=0,**k): return t.n("VectorMath",out,operation=op,**{f"i_{i}":x for i,x in enumerate(a)},**k)
    def mix(t,f,a,b,kind="MIX"):
        q=t.t.nodes.new("ShaderNodeMix"); q.data_type="RGBA"; q.blend_type=kind
        for i,x in((0,f),(6,a),(7,b)):
            if hasattr(x,"links"): t.link(x,q.inputs[i])
            else: q.inputs[i].default_value=x if i==0 else (*x,1)
        return q.outputs[2]
    def ramp(t,x,a,b,lo=0.,hi=1.): return t.n("MapRange",interpolation_type="SMOOTHSTEP",i_0=x,i_1=a,i_2=b,i_3=lo,i_4=hi)
    def noise(t,v,sc,de=4.,ro=.55,out=0,di=0.): return t.n("TexNoise",out,i_Vector=v,i_Scale=sc,i_Detail=de,i_Roughness=ro,i_Distortion=di)
    def bump(t,h,dist,st=1.,nrm=None): k=dict(i_Strength=st,i_Distance=dist,i_Height=h); nrm is not None and k.update(i_Normal=nrm); return t.n("Bump",**k)
    def out(t,x): t.link(x,t.o.inputs["Surface"])
def attr(me,k,x,dom="POINT"): x=np.asarray(x,np.float32); me.attributes.new(k,"FLOAT" if x.ndim==1 else "FLOAT_VECTOR",dom).data.foreach_set("value" if x.ndim==1 else "vector",x.ravel())
def mesh(n,V,F,m=None,at={},uv=None,sub=0,thick=0,smooth=True,coll=None):
    me=bpy.data.meshes.new(n); V=np.asarray(V,np.float32); F=np.asarray(F,np.int32); k=F.shape[1]; me.vertices.add(len(V)); me.vertices.foreach_set("co",V.ravel()); me.loops.add(F.size); me.loops.foreach_set("vertex_index",F.ravel()); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start",np.arange(0,F.size,k,dtype=np.int32)); me.polygons.foreach_set("loop_total",np.full(len(F),k,np.int32)); me.polygons.foreach_set("use_smooth",np.full(len(F),smooth)); me.update(calc_edges=True); me.validate(clean_customdata=False)
    o=bpy.data.objects.new(n,me); (coll or bpy.context.scene.collection).objects.link(o)
    if uv is not None: l=me.uv_layers.new(name="uv"); l.data.foreach_set("uv",np.asarray(uv,np.float32).ravel())
    for a,x in at.items(): attr(me,a,x)
    if thick: d=o.modifiers.new("t","SOLIDIFY"); d.thickness=thick; d.offset=0; d.use_even_offset=False
    if sub: d=o.modifiers.new("f","SUBSURF"); d.levels=d.render_levels=sub; d.uv_smooth="NONE"
    for x in (m if isinstance(m,(list,tuple)) else [m] if m else []): me.materials.append(x.m if isinstance(x,Mat) else x)
    return o
def put(o,P):
    d=o.data
    if o.type=="CURVES": d.points.foreach_set("position",np.asarray(P,np.float32).ravel())
    else: d.vertices.foreach_set("co",np.asarray(P,np.float32).ravel())
    d.update_tag(); o.type=="CURVES" or d.update()
def curves(n,X,ra,m,at={}):
    c=bpy.data.hair_curves.new(n); N,M=X.shape[:2]; c.add_curves([M]*N); c.points.foreach_set("position",np.asarray(X,np.float32).ravel()); c.points.foreach_set("radius",np.broadcast_to(np.asarray(ra,np.float32),(N,M)).astype(np.float32).ravel()); [c.attributes.new(a,"FLOAT","CURVE").data.foreach_set("value",np.asarray(x,np.float32)) for a,x in at.items()]; o=bpy.data.objects.new(n,c); bpy.context.scene.collection.objects.link(o); c.materials.append(m.m if isinstance(m,Mat) else m); return o
def grid(n,m,wrap=False): k=np.arange(n*m).reshape(n,m); j=np.roll(k,-1,1) if wrap else k[:,1:]; i=k if wrap else k[:,:-1]; return np.stack([i[:-1],j[:-1],j[1:],i[1:]],-1).reshape(-1,4)
def tube(P,r,k=12,wrap=False,up=None):
    """P (n,3), r (n,) or (n,k): points of a tube; frames by parallel transport"""
    P=np.asarray(P,float); n=len(P); T=un(np.gradient(P,axis=0)) if not wrap else un(np.roll(P,-1,0)-np.roll(P,1,0)); a=np.zeros((n,3)); a0=np.array(up if up is not None else ([0,0,1.] if abs(T[0,2])<.9 else [1.,0,0])); a[0]=un(a0-T[0]*(T[0]@a0))
    for i in range(1,n): a[i]=un(a[i-1]-T[i]*(T[i]@a[i-1]))
    b=np.cross(T,a); f=np.arange(k)/k*2*np.pi; r=np.broadcast_to(np.asarray(r,float).reshape(n,-1),(n,k)); return P[:,None]+(a[:,None]*np.cos(f)[None,:,None]+b[:,None]*np.sin(f)[None,:,None])*r[...,None]
def area(loc,at,w,h,e,col=(1,1,1),cam=False,name="lamp",shape="RECTANGLE",spread=None):
    l=bpy.data.objects.new(name,bpy.data.lights.new(name,"AREA")); bpy.context.scene.collection.objects.link(l); l.data.shape=shape; l.data.size,l.data.size_y=w,h; l.data.energy=e; l.data.color=col; l.location=loc; l.rotation_euler=(Vector(at)-Vector(loc)).to_track_quat("-Z","Y").to_euler(); l.visible_camera=cam
    if spread: l.data.spread=math.radians(spread)
    return l
def sun(d,e,ang=.5,col=(1,1,1)): l=bpy.data.objects.new("sun",bpy.data.lights.new("sun","SUN")); bpy.context.scene.collection.objects.link(l); l.data.energy=e; l.data.angle=math.radians(ang); l.data.color=col; l.rotation_euler=(-Vector(d)).to_track_quat("-Z","Y").to_euler(); return l
def world(col,k):
    s=bpy.context.scene; w=s.world or bpy.data.worlds.new("w"); s.world=w; w.use_nodes=True; b=w.node_tree.nodes["Background"]; b.inputs[0].default_value=(*col,1); b.inputs[1].default_value=k; return w
def camera(loc,at,lens,fstop=None,focus=None,roll=0.,sensor=36.):
    """lens for a 36 mm wide picture"""
    s=bpy.context.scene; c=s.camera or bpy.data.objects.new("cam",bpy.data.cameras.new("cam")); 
    if c.name not in s.collection.objects: s.collection.objects.link(c)
    s.camera=c; c.data.sensor_width=sensor; c.data.sensor_fit="HORIZONTAL"; c.data.lens=lens; c.data.clip_start=.01; c.data.clip_end=60000; c.location=loc; c.rotation_euler=(Vector(at)-Vector(loc)).to_track_quat("-Z","Y").to_euler()
    if roll: c.rotation_euler=(c.rotation_euler.to_matrix()@Matrix.Rotation(roll,3,"Z")).to_euler()
    c.data.dof.use_dof=bool(fstop)
    if fstop: c.data.dof.aperture_fstop=fstop; c.data.dof.focus_distance=(Vector(focus if focus is not None else at)-Vector(loc)).length; c.data.dof.aperture_blades=0
    return c
def shoot(f,quick=False): bpy.context.scene.render.filepath=f; bpy.ops.render.render(write_still=True)
def probe(pts,W,H,tag=""):
    """names what lies under picture points "u,v_u,v" """
    sc=bpy.context.scene; bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); cm=sc.camera; fr=cm.data.view_frame(scene=sc); xs=[p.x for p in fr]; ys=[p.y for p in fr]; z=fr[0].z
    for q in pts.split("_"):
        u,v=[float(a) for a in q.split(",")]; p=cm.matrix_world@Vector((min(xs)+(max(xs)-min(xs))*u/W,max(ys)-(max(ys)-min(ys))*v/H,z)); o=cm.matrix_world.translation.copy(); d=(p-o).normalized()
        for k in range(6):
            ok,loc,no,fi,ob,_=sc.ray_cast(dg,o,d)
            if not ok: break
            me=ob.evaluated_get(dg).data; ma=me.materials[me.polygons[fi].material_index].name if me.materials else ""; print("PROBE",tag,q,k,ob.name,ma,[round(a,4) for a in loc],"front" if no.dot(d)<0 else "back",flush=True); o=loc+d*.0004
