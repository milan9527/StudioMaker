# blender -b -P stage.py -- folder out mode(stills:t,..|clip:a-b) : several persons in one place, filmed shot by shot
import bpy,sys,math,json,os,numpy as np; from mathutils import Vector,Matrix,Euler
a=sys.argv[sys.argv.index("--")+1:]; D0,O,MODE=a[:3]; sys.path.insert(0,D0); C=json.load(open(D0+"/stage.json")); FPS=24
bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; s.render.engine="CYCLES"; c=bpy.context.preferences.addons["cycles"].preferences; c.compute_device_type="OPTIX"; c.get_devices(); [setattr(d,"use",d.type!="CPU") for d in c.devices]; s.cycles.device="GPU"
def mat(n): m=bpy.data.materials.new(n); m.use_nodes=True; t=m.node_tree; return m,t,t.nodes["Principled BSDF"]
w=bpy.data.worlds.new("w"); s.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[0].default_value=(.030,.045,.065,1)
bpy.ops.mesh.primitive_plane_add(size=60,location=(0,6,0)); m,t,b=mat("stone"); tc=t.nodes.new("ShaderNodeTexCoord"); br=t.nodes.new("ShaderNodeTexBrick"); br.inputs["Scale"].default_value=60; br.inputs["Color1"].default_value=(.055,.062,.072,1); br.inputs["Color2"].default_value=(.036,.042,.052,1); br.inputs["Mortar"].default_value=(.010,.012,.016,1); br.inputs["Mortar Size"].default_value=.012; t.links.new(tc.outputs["UV"],br.inputs["Vector"]); t.links.new(br.outputs[0],b.inputs["Base Color"]); ns=t.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value=90; ns.inputs["Detail"].default_value=8; t.links.new(tc.outputs["UV"],ns.inputs["Vector"]); rr=t.nodes.new("ShaderNodeMapRange"); rr.inputs["From Min"].default_value=.35; rr.inputs["From Max"].default_value=.65; rr.inputs["To Min"].default_value=.16; rr.inputs["To Max"].default_value=.55; t.links.new(ns.outputs[0],rr.inputs["Value"]); t.links.new(rr.outputs[0],b.inputs["Roughness"]); bp_=t.nodes.new("ShaderNodeBump"); bp_.inputs["Strength"].default_value=.25; bp_.inputs["Distance"].default_value=.01; t.links.new(br.outputs[1],bp_.inputs["Height"]); bp_.invert=True; t.links.new(bp_.outputs[0],b.inputs["Normal"]); bpy.context.object.data.materials.append(m)
rng=np.random.default_rng(3)
for i in range(70):
    x,z,y=rng.uniform(-9,9),abs(rng.normal(0,1.9))+.35,rng.uniform(6.5,15); bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=rng.uniform(.03,.09),location=(x,y,z)); o=bpy.context.object; m,t,b=mat("lamp"); b.inputs["Emission Color"].default_value=(1,.50,.18,1) if rng.random()<.76 else (.35,.62,1,1); b.inputs["Emission Strength"].default_value=rng.uniform(8,26); o.data.materials.append(m)
bpy.ops.mesh.primitive_plane_add(size=60,location=(0,17,8),rotation=(math.pi/2,0,0)); m,t,b=mat("dusk"); g=t.nodes.new("ShaderNodeTexCoord"); sg=t.nodes.new("ShaderNodeSeparateXYZ"); t.links.new(g.outputs["Generated"],sg.inputs[0]); rr=t.nodes.new("ShaderNodeValToRGB"); rr.color_ramp.elements[0].position=.30; rr.color_ramp.elements[0].color=(.060,.085,.110,1); rr.color_ramp.elements[1].position=.62; rr.color_ramp.elements[1].color=(.006,.012,.026,1); t.links.new(sg.outputs[1],rr.inputs[0]); t.links.new(rr.outputs[0],b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value=1; b.inputs["Base Color"].default_value=(0,0,0,1); bpy.context.object.data.materials.append(m)
rng=np.random.default_rng(8)          # lamps all round, for every direction one films in
for i in range(170):
    an,rr_=rng.uniform(0,2*math.pi),rng.uniform(6.5,14); x,y,z=rr_*math.cos(an),rr_*math.sin(an),abs(rng.normal(0,1.5))+.4
    if y<-3 and abs(x)<5: continue
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=rng.uniform(.03,.08),location=(x,y,z)); o=bpy.context.object; m,t,b=mat("lamp"); b.inputs["Emission Color"].default_value=(1,.50,.18,1) if rng.random()<.76 else (.35,.62,1,1); b.inputs["Emission Strength"].default_value=rng.uniform(8,24); o.data.materials.append(m)
for m_ in bpy.data.materials:          # the lamps are seen and mirrored; they are too far to light anybody, and counting them as lights costs ten times the render time
    if m_.name.startswith("lamp"): m_.cycles.emission_sampling="NONE"
FLOOR=[o for o in bpy.data.objects if o.data.materials and o.data.materials[0].name.startswith("stone")]
cam=bpy.data.objects.new("c",bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera=cam; cam.data.dof.use_dof=True
QK=float(os.environ.get("QUICK","1")); s.render.resolution_x,s.render.resolution_y=[int(x_*QK) for x_ in C["size"]]; s.cycles.samples=C.get("samples",64) if QK==1 else 24; s.cycles.use_denoising=True; s.cycles.denoiser="OPENIMAGEDENOISE"; s.cycles.denoising_use_gpu=True; s.cycles.max_bounces=6; s.render.use_persistent_data=True; s.view_settings.view_transform="Khronos PBR Neutral"; s.view_settings.look="None"; s.view_settings.exposure=.10
CODE=compile(open(D0+"/person.py").read(),"person","exec"); WHO={}
for p in C["people"]:
    g=dict(__name__="person",D=f"{D0}/{p['id']}",TAKE=f"{D0}/{p['id']}",FPS=FPS,s=s,PLACE=p["place"],FLOOR=FLOOR,cam=cam); exec(CODE,g); WHO[p["id"]]=g; print("built",p["id"],flush=True)
N=C["frames"]; E=lambda u: u*u*(3-2*u)
def frame(i):
    t=i/FPS; k=max(j for j,x in enumerate(C["shots"]) if x["t"]<=t+1e-6); S=C["shots"][k]; e=C["shots"][k+1]["t"] if k+1<len(C["shots"]) else N/FPS; u=E(min(max((t-S["t"])/(e-S["t"]),0),1)); mix=lambda key: Vector(S[key]).lerp(Vector(S.get(key+"2",S[key])),u)
    p,q=mix("from"),mix("to"); d=(q-p).normalized(); cam.location=p; cam.rotation_euler=d.to_track_quat("-Z","Y").to_euler(); cam.data.lens=S["lens"]; cam.data.dof.aperture_fstop=S.get("fstop",2.8); bpy.context.view_layer.update()
    for w,g in WHO.items(): g["pose"](min(i,g["n"]-1))
    f=WHO[S["focus"]]["eyes"](); cam.data.dof.focus_distance=max((f-p).dot(d),.2)
fr=[int(float(x)*FPS) for x in MODE.split(":")[1].split(",")] if MODE.startswith("stills") else range(*[int(x) for x in MODE.split(":")[1].split("-")])
for i in fr: frame(min(i,N-1)); s.render.filepath=f"{O}/f{i:04d}.png"; bpy.ops.render.render(write_still=True); print("FRAME",i,flush=True)
