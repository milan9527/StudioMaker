# blender -b lib/zhou/model.blend -P libshow.py -- OUT : does the saved model act? expressions, gaze, turn of the head, as anyone else would use it
import bpy,sys,os,math; sys.path.insert(0,os.getcwd()); from bk import *; from mathutils import Vector
O=sys.argv[sys.argv.index("--")+1]; os.makedirs(O,exist_ok=True); s=bpy.context.scene; s.render.engine="CYCLES"; c=bpy.context.preferences.addons["cycles"].preferences; c.compute_device_type="OPTIX"; c.get_devices(); [setattr(d,"use",d.type=="OPTIX") for d in c.devices]; s.cycles.device="GPU"; s.cycles.samples=90; s.cycles.use_denoising=True; s.render.resolution_x,s.render.resolution_y=700,840; s.view_settings.view_transform="AgX"
world((.050,.060,.075),1.); area((1.9,-2.6,2.9),(0,0,1.5),1.,1.,118,(1,.90,.785)); area((-2.7,-2.5,1.5),(0,0,1.3),2.4,2.4,30,(.74,.85,1.)); area((-1.8,2.1,2.7),(0,0,1.3),.5,2.0,170,(.68,.83,1.))
K=bpy.data.objects["面部"].data.shape_keys.key_blocks; R=bpy.data.objects["周瑜"]; B=bpy.data.objects["骨骼"].pose.bones; [setattr(b,"rotation_mode","XYZ") for b in B]; camera((-.45,-2.9,1.72),(0,-.05,1.69),36*2.93/(.34*700/840)); print("keys",[k.name for k in K][:60])
def go(n,ex={},look=(0,0),head=(0,0,0)):
    for k in K[1:]:
        if not (k.name.startswith(("eyeLookDown","eyeLookUp"))): k.value=ex.get(k.name,0.)
    R["看左右"],R["看上下"]=map(float,look); R.update_tag(); [setattr(B[b],"rotation_euler",[math.radians(a*w) for a in (0,head[1],head[0])]) for b,w in(("neck",.45),("head",.55))]; bpy.context.view_layer.update(); s.render.filepath=os.path.abspath(f"{O}/{n}.png"); bpy.ops.render.render(write_still=True); print("FRAME",n,flush=True)
LR=lambda n,v:{n+"_L":v,n+"_R":v}
go("rest"); go("blink",LR("eyeBlink",1.)); go("smile",{**LR("mouthSmile",.55),**LR("cheekSquint",.35),**LR("eyeSquint",.2)}); go("talk",{"jawOpen":.45,"mouthFunnel":.2}); go("look",{},(18,-12)); go("turn",{**LR("browDown",.5)},(10,0),(6,22,0)); go("nod",{},(0,-4),(16,0,0))

# the whole man: the movements kept in the file, and single bones turned by hand
rg=bpy.data.objects["骨骼"]; s.render.resolution_x,s.render.resolution_y=640,860
[setattr(k,"value",0) for k in K[1:] if not k.name.startswith(("eyeLookDown","eyeLookUp"))]
def full(n,act,fr,an=-25):
    rg.animation_data.action=bpy.data.actions[act] if act else None; 
    if act and hasattr(rg.animation_data,"action_slot") and rg.animation_data.action_slot is None and bpy.data.actions[act].slots: rg.animation_data.action_slot=bpy.data.actions[act].slots[0]
    s.frame_set(fr); bpy.context.view_layer.update(); q=(rg.matrix_world@rg.pose.bones["root"].matrix).translation; a=math.radians(an); camera((q.x+math.sin(a)*5,q.y-math.cos(a)*5,1.05),(q.x,q.y,.95),36*5/(2.15*640/860)); s.render.filepath=os.path.abspath(f"{O}/{n}.png"); bpy.ops.render.render(write_still=True); print("FRAME",n,flush=True)
full("walk20","走路",20); full("salute","作揖与指点",82); full("point","作揖与指点",200)
rg.animation_data.action=None; [(setattr(b,"rotation_euler",(0,0,0)),setattr(b,"location",(0,0,0))) for b in B]
for f in("index","middle","ring","pinky"):
    for j,a in((1,65),(2,80),(3,50)): B[f"{f}{j}.L"].rotation_euler.z=math.radians(a)
B["lowarm.L"].rotation_euler.z=math.radians(80); B["lowarm.R"].rotation_euler.z=math.radians(35); B["upleg.R"].rotation_euler.z=math.radians(-20); B["lowleg.R"].rotation_euler.z=math.radians(30); full("byhand",None,1)
