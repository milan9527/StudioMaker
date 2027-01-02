# blender -b -P hv.py -- out W H smp light "name,angle,tilt,x,z,height" ...   (mm; the head alone)
import sys,os,json; sys.path.insert(0,os.getcwd()); from bk import *; import hb
O,W,H,SMP,LI,*VW=sys.argv[sys.argv.index("--")+1:]; W,H=int(W),int(H); os.makedirs(O,exist_ok=True); s=start(W,H,int(SMP),.012); E=os.environ; A=hb.Head(E.get("HEAD","bald_2")); A.pose(json.loads(E.get("EXPR") or "{}"),json.loads(E.get("LOOK") or "[0,0]"))
if E.get("HAIRF"): import hair2; hair2.Hair(E["HAIRF"])
if E.get("CLAY"): c=Mat("clay",Base_Color=(.5,.48,.46),Roughness=.55); [o.data.materials.clear() or o.data.materials.append(c.m) for o in A.objs() if o.type=="MESH" and o.name.startswith("head")]
sc=bpy.context.scene
if LI=="flat": world((.9,.95,1.),.55); area((0,-1.6,.5),(0,0,0),1.6,1.6,17,(1,.98,.95)); area((-1.2,-1.,.1),(0,0,0),1.2,1.2,5); area((1.2,-1.,.1),(0,0,0),1.2,1.2,5); sc.view_settings.view_transform="Standard"; sc.view_settings.look="None"
else:          # film light: a soft key from his front left, little fill, a cool rim
    world((.05,.065,.085),1.); area((.85,-1.15,.55),(0,-.05,.02),.55,.55,21,(1,.90,.78)); area((-1.3,-1.1,.0),(0,0,0),1.4,1.4,4.2,(.72,.84,1.)); area((-.75,.95,.55),(0,0,.05),.35,1.,26,(.66,.82,1.)); area((.9,.8,.5),(0,0,.05),.35,1.,10,(1.,.86,.7)); sc.view_settings.exposure=float(E.get("EXPO") or 0)
for v in VW:
    n,a,t,x,z,h=v.split(","); a,t,x,z,h=map(float,(a,t,x,z,h)); a,t=math.radians(a),math.radians(t); d=1.5; di=np.array([math.sin(a)*math.cos(t),-math.cos(a)*math.cos(t),math.sin(t)]); ri=np.array([math.cos(a),math.sin(a),0]); at=np.array([0,-.055,z/1000])+ri*x/1000; camera(tuple(at+di*d),tuple(at),36*d/(h/1000*W/H)); shoot(f"{O}/{n}.png"); print("FRAME",n,flush=True)
