# blender -b -P movie.py -- ACT OUT W H SMP view from to [step] : the man moved by his skeleton; view = angle,tilt,x,z,height(m)
import sys,os,json,math,time; sys.path.insert(0,os.getcwd()); from bk import *; import fz; from wear import Wear
A_,O,W,H,SMP,VW,F0,F1,*ST=sys.argv[sys.argv.index("--")+1:]; W,H,F0,F1=int(W),int(H),int(F0),int(F1); ST=int(ST[0]) if ST else 1; os.makedirs(O,exist_ok=True); s=start(W,H,int(SMP),.02); s.render.use_persistent_data=False; M=fz.Man(); HM=M.HM; w=Wear("rig.npz","d/"); Z=np.load(f"act_{A_}.npz"); SK=np.load(f"sim_{A_}.npz")["skirt"]; C=np.load("d/cloth.npz"); B=np.load("d/boots.npz"); HD=np.load("d/hands.npz"); sc=bpy.context.scene; K=w.K
t=np.linspace(0,1,60); prof=np.array([(-60.,0.),(6.2,0.)]+[(6.2+2.4*math.sin(a),2.4*(1-math.cos(a))) for a in np.linspace(0,math.pi/2,30)[1:]]+[(8.6,12.)]); BG=mesh("ground",np.concatenate([np.c_[np.full(len(prof),x),prof] for x in(-60.,60.)]),np.array([[i,i+len(prof),i+len(prof)+1,i+1] for i in range(len(prof)-1)]),None); g=Mat("ground",Roughness=.72,Specular_IOR_Level=.25); gn=g.noise(g.n("TexCoord",3),2.2,6.,.6); g.set("Base Color",g.mix(gn,(.070,.074,.080),(.145,.150,.158))); BG.data.materials.append(g.m)
world((.050,.060,.075),1.); area((1.9,-2.6,2.9),(0,0,1.25),1.0,1.0,125,(1,.90,.785)); area((-2.7,-2.5,1.5),(0,0,1.0),2.4,2.4,26,(.74,.85,1.)); area((-1.8,2.1,2.7),(0,0,1.3),.5,2.0,170,(.68,.83,1.)); area((2.1,1.9,2.2),(0,0,1.2),.5,2.0,80,(1.,.86,.70)); LT=[(o,o.location.copy()) for o in bpy.data.objects if o.type=="LIGHT"]
import swordmat; SO,SL,SLV,SLP=swordmat.build(fz); bind={}
def verts(o): a=np.empty(len(o.data.vertices)*3,np.float32); o.data.vertices.foreach_get("co",a); return a.reshape(-1,3).astype(float)
SH=verts(M.O["shirt"]); HO=M.H.o; sh_w=np.zeros(3)
NM=dict(handL="handL",handR="handR",bodice="bodice",**{k:k for k in("collarL","collarR","whiteL","whiteR","bootL","bootR","soleL","soleR")}); BV={k:verts(M.O[k]) for k in NM}; HV={S:HD[S+"_k"] for S in "LR"}
tr=bpy.data.objects.get("trousers"); TV=verts(tr) if tr else None
def setv(o,V): o.data.vertices.foreach_set("co",np.asarray(V,np.float32).ravel()); o.data.update()
z_=HM[2,3]; y_=HM[1,3]
def headw(V): h=V[:,2]-z_; jaw=np.interp(V[:,1]-y_,[-.11,.0,.06],[-.095,-.045,-.035]); w1=S_((h-jaw+.030)/.055); w0=1-S_((h+.150)/.060); return w1,(1-w1)*(1-w0),(1-w1)*w0
def expr(f):
    e={}; 
    for c in BL: d=(f-c)/2.; b=max(0.,1-abs(d)/1.6); b=b*b*(3-2*b); e["eyeBlink_L"]=max(e.get("eyeBlink_L",0),b); e["eyeBlink_R"]=e["eyeBlink_L"]
    if A_=="two": q=float(S_((f-46)/20.)*(1-S_((f-176)/16.))); e.update(mouthSmile_L=.22*q,mouthSmile_R=.22*q); p=float(S_((f-192)/18.)); e.update(browDown_L=.32*p,browDown_R=.32*p)
    return e
BL=(52,104,141) if A_=="walk" else (40,116,158,192); vw=[float(x) for x in VW.split(",")]; P0=Z["P"][:,0]; sm=np.stack([np.convolve(np.pad(P0[:,a],12,mode="edge"),np.ones(25)/25,"valid") for a in range(3)],1)
for f in range(F0,min(F1,len(Z["G"])),ST):
    T0=time.time(); G=Z["G"][f].astype(float); th=Z["flap"][f]
    for k in w.V: k in M.O and setv(M.O[k],w.thing(k,G,th))
    for o in SO: o.matrix_world=Matrix(Z["sword"][f].astype(float).tolist())
    q=w.tilt(SLV,SLP,SLV[:,2]<1.03-.004,th); setv(SL,q@G[0][:,:3].T+G[0][:,3]); setv(M.O["skirt"],SK[f])
    for k,n in NM.items(): setv(M.O[k],w.skin(n,BV[k],G))
    tr and setv(tr,w.skin("trousers",TV,G)); q=G[K["c_spine3"]]; setv(M.O["shirt"],SH@q[:,:3].T+q[:,3])
    Gh=np.eye(4); Gh[:3]=G[K["c_head"]]; M.H.pose(expr(f),(0.,float(-9*S_((f-76)/22.)*(1-S_((f-124)/22.))) if A_=="two" else 0.)); X=verts(HO); Wd=X@HM[:3,:3].T+HM[:3,3]; a=headw(Wd); Y=sum(wi[:,None]*(Wd@G[K[n]][:,:3].T+G[K[n]][:,3]) for wi,n in zip(a,("c_head","c_neck","c_spine3"))); F=Gh@HM; iF=np.linalg.inv(F); setv(HO,Y@iF[:3,:3].T+iF[:3,3]); M.H.frame(F); M.hr.frame(F)
    c=sm[f]*[1,1,0]; an,ti,x,z,h=vw; an,ti=math.radians(an),math.radians(ti); [(setattr(o,"location",l+Vector((c[0],c[1],0))),) for o,l in LT]; d=max(3.4,h*2.4); di=np.array([math.sin(an)*math.cos(ti),-math.cos(an)*math.cos(ti),math.sin(ti)]); ri=np.array([math.cos(an),math.sin(an),0]); at=c+[0,-.05,z]+ri*x; camera(tuple(at+di*d),tuple(at),36*d/(h*W/H)); BG.rotation_euler=(0,0,0); BG.location=(0,0,.0); s.cycles.seed=f; shoot(f"{O}/{f:04d}.png"); print("FRAME",f,round(time.time()-T0,1),"s",flush=True)
