# blender -b RIGGED.blend -P look.py -- OUT_DIR ACTION:FRAME[:ANGLE] ... : pictures of the person in his movements (path-traced)
import bpy, sys, os, math, numpy as np; from mathutils import Vector
O, *A = sys.argv[sys.argv.index("--") + 1:]; os.makedirs(O, exist_ok=True); s = bpy.context.scene; s.render.engine = "CYCLES"; p = bpy.context.preferences.addons["cycles"].preferences
for t in ("OPTIX", "CUDA"):
    try: p.compute_device_type = t; p.get_devices(); s.cycles.device = "GPU"; [setattr(d, "use", d.type == t) for d in p.devices]; break
    except Exception: pass
s.cycles.samples = 64; s.cycles.use_denoising = True; s.render.resolution_x, s.render.resolution_y = 640, 860; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.09, .11, .14, 1)
def lamp(at, e, size, col): l = bpy.data.lights.new("l", "AREA"); l.energy, l.size, l.color = e, size, col; o = bpy.data.objects.new("l", l); s.collection.objects.link(o); o.location = at; o.rotation_euler = (Vector((0, 0, 1)) - Vector(at)).to_track_quat("-Z", "Y").to_euler(); return o
LT = [(o, o.location.copy()) for o in (lamp((1.9, -2.6, 2.9), 170, 1., (1, .9, .78)), lamp((-2.7, -2.5, 1.5), 50, 2.4, (.74, .85, 1.)), lamp((-1.8, 2.1, 2.7), 150, 1.5, (.7, .84, 1.)))]; cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera = cam; rig = bpy.data.objects["骨骼"]
for a in A:
    n, f, *an = a.split(":"); act = bpy.data.actions.get(n); rig.animation_data_create(); rig.animation_data.action = act
    if act and hasattr(rig.animation_data, "action_slot") and rig.animation_data.action_slot is None and act.slots: rig.animation_data.action_slot = act.slots[0]
    s.frame_set(int(f)); bpy.context.view_layer.update(); q = (rig.matrix_world @ rig.pose.bones["root"].matrix).translation; an = math.radians(float(an[0]) if an else -25.); cam.location = (q.x + math.sin(an) * 5, q.y - math.cos(an) * 5, 1.05); cam.rotation_euler = (Vector((q.x, q.y, .95)) - cam.location).to_track_quat("-Z", "Y").to_euler(); cam.data.sensor_fit = "VERTICAL"; cam.data.sensor_height = 36; cam.data.lens = 36 * 5 / 2.15; [setattr(o, "location", l + Vector((q.x, q.y, 0))) for o, l in LT]; s.render.filepath = os.path.abspath(f"{O}/{n}_{f}.png"); bpy.ops.render.render(write_still=True); print("FRAME", n, f, flush=True)
