import bpy,sys,math; from mathutils import Vector,Matrix
a=sys.argv[sys.argv.index("--")+1:]; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=a[0]); s=bpy.context.scene; M=[o for o in s.objects if o.type=="MESH"]
for o in M:
    o.parent=None; o.data.transform(Matrix.Rotation(math.pi,4,"Z"))
    for m in o.data.materials: b=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED"); [b.inputs["Metallic"].links and m.node_tree.links.remove(b.inputs["Metallic"].links[0])]; b.inputs["Metallic"].default_value=0; b.inputs["Specular IOR Level"].default_value=.1
s.render.engine="CYCLES"; c=bpy.context.preferences.addons["cycles"].preferences; c.compute_device_type="OPTIX"; c.get_devices(); [setattr(d,"use",True) for d in c.devices]; s.cycles.device="GPU"; s.cycles.samples=64; s.view_settings.view_transform="Standard"
w=bpy.data.worlds.new("w"); s.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[0].default_value=(.8,.8,.82,1); w.node_tree.nodes["Background"].inputs[1].default_value=1.0
D=.5/math.tan(.1); cam=bpy.data.objects.new("c",bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera=cam; cam.data.angle=.2; s.render.resolution_x=s.render.resolution_y=1536
for n,az in (("back",180),("left",90),("right",-90)):
    A=math.radians(az); cam.location=(math.sin(A)*D,-math.cos(A)*D,0); cam.rotation_euler=(math.pi/2,0,A); s.render.filepath=f"{a[1]}/flat_{n}.png"; bpy.ops.render.render(write_still=True)
