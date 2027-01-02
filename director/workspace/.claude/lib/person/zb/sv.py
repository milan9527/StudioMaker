# blender -b -P sv.py -- out W H smp light "name,angle,tilt,x,z,height(m)" ...
import sys,os,json; sys.path.insert(0,os.getcwd()); from bk import *; import fz
O,W,H,SMP,LI,*VW=sys.argv[sys.argv.index("--")+1:]; W,H=int(W),int(H); os.makedirs(O,exist_ok=True); s=start(W,H,int(SMP),.015); E=os.environ; M=fz.Man(); sc=bpy.context.scene
if E.get("EXPR"): M.H.pose(json.loads(E["EXPR"]),json.loads(E.get("LOOK") or "[0,0]")); M.H.frame(M.HM)
t=np.linspace(0,1,60); prof=np.array([(-9.,0.),(2.2,0.)]+[(2.2+2.4*math.sin(a),2.4*(1-math.cos(a))) for a in np.linspace(0,math.pi/2,30)[1:]]+[(4.6,9.)]); BG=mesh("ground",np.concatenate([np.c_[np.full(len(prof),x),prof] for x in(-60.,60.)]),np.array([[i,i+len(prof),i+len(prof)+1,i+1] for i in range(len(prof)-1)]),Mat("ground",Base_Color=(.105,.112,.120),Roughness=.75,Specular_IOR_Level=.2))
if LI=="film":
    world((.050,.060,.075),1.); area((1.9,-2.6,2.9),(0,0,1.25),1.0,1.0,118,(1,.90,.785)); area((-2.7,-2.5,1.5),(0,0,1.0),2.4,2.4,21,(.74,.85,1.)); area((-1.8,2.1,2.7),(0,0,1.3),.5,2.0,170,(.68,.83,1.)); area((2.1,1.9,2.2),(0,0,1.2),.5,2.0,75,(1.,.86,.70))
else: world((.55,.57,.60),.8); area((1.6,-3.,2.8),(0,0,1.),2.5,2.5,150)
LT=[(o,o.location.copy()) for o in bpy.data.objects if o.type=='LIGHT']
for v in VW:
    n,a,t,x,z,h=v.split(","); a,t,x,z,h=map(float,(a,t,x,z,h)); a,t=math.radians(a),math.radians(t); d=float(E.get("DIST") or max(3.2,h*2.4)); di=np.array([math.sin(a)*math.cos(t),-math.cos(a)*math.cos(t),math.sin(t)]); ri=np.array([math.cos(a),math.sin(a),0]); at=np.array([0,-.05,z])+ri*x; BG.rotation_euler=(0,0,a); rl=Matrix.Rotation(a if abs(a)>1.9 else 0.,4,'Z'); [(setattr(o,'location',rl@l),setattr(o,'rotation_euler',(Vector((0,0,1.2))-rl@l).to_track_quat('-Z','Y').to_euler())) for o,l in LT]; camera(tuple(at+di*d),tuple(at),36*d/(h*W/H)); shoot(f"{O}/{n}.png"); print("FRAME",n,flush=True)
