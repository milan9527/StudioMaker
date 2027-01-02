# blender -b -P lib1.py -- OUT : 周瑜 as a library model that can act: OUT/model.blend (expressions, gaze, head and neck), OUT/web.glb, OUT/info.json
import sys,os,json,time; sys.path.insert(0,os.getcwd()); from bk import *; import fz,numpy as np
O=sys.argv[sys.argv.index("--")+1]; os.makedirs(O,exist_ok=True); s=start(1280,960,64,.02); T0=time.time(); M=fz.Man(); H=M.H; HM=M.HM; sc=bpy.context.scene; say=lambda *a:print(*a,round(time.time()-T0),"s",flush=True)
def coll(n):
    c=bpy.data.collections.get(n)
    if not c: c=bpy.data.collections.new(n); sc.collection.children.link(c)
    return c
def to(o,n): [c.objects.unlink(o) for c in list(o.users_collection)]; coll(n).objects.link(o)
def co(o):
    if o.type=="CURVES": a=np.empty(len(o.data.points)*3,np.float32); o.data.attributes["position"].data.foreach_get("vector",a)
    else: a=np.empty(len(o.data.vertices)*3,np.float32); o.data.vertices.foreach_get("co",a)
    return a.reshape(-1,3).astype(float)
W=lambda P:P@HM[:3,:3].T+HM[:3,3]
# ---- everything of the face that moves: read in every expression once
H.pose({},(0,0)); N2=224653; q=H.q[:,0].reshape(-1,4); uv=np.load("zy/d/bald_2_dense.npz")["uv"][:,0].reshape(-1,4,2); bk_=np.load("zy/d/bald_2_dense.npz")["back"][::4]; soft=[l[0] for l in H.LA]+[H.BR[0]]+[t[0] for t in H.TT]+[t[0] for t in H.TL]; base={o:co(o) for o in soft}; hb0=co(H.o)[:N2]; D={}
for e in H.ex:
    H.pose({e:1.},(0,0)); D[e]=(co(H.o)[:N2]-hb0,{o:co(o)-base[o] for o in soft})
H.pose({},(0,0)); say("expressions",len(D))
def keys(o,deltas,lead=None):
    o.shape_key_add(name="Basis",from_mix=False)
    for e,d in deltas.items():
        if np.abs(d).max()<4e-5: continue
        k=o.shape_key_add(name=e,from_mix=False); a=np.empty(len(o.data.vertices)*3,np.float32); o.data.vertices.foreach_get("co",a); k.data.foreach_set("co",(a+(d@HM[:3,:3].T).astype(np.float32).ravel())); k.slider_min,k.slider_max=-.3,1.3; k.value=0.
        if lead: dr=k.driver_add("value").driver; dr.type="AVERAGE"; v=dr.variables.new(); v.targets[0].id_type="KEY"; v.targets[0].id=lead.data.shape_keys; v.targets[0].data_path=f'key_blocks["{e}"].value'
old=H.o; at={}
for a in old.data.attributes:
    if a.domain=="POINT" and not a.name.startswith((".","position")) and a.data_type in("FLOAT","FLOAT_VECTOR"): n=3 if a.data_type=="FLOAT_VECTOR" else 1; x=np.empty(len(a.data)*n,np.float32); a.data.foreach_get("vector" if n==3 else "value",x); at[a.name]=x.reshape(-1,3)[:N2] if n==3 else x[:N2]
face=mesh("面部",W(hb0),q,[m for m in old.data.materials],at,uv); face.data.polygons.foreach_set("material_index",bk_.astype(np.int32)); keys(face,{e:d for e,(d,_) in D.items()}); to(face,"面容"); bpy.data.objects.remove(old); say("face",len(face.data.vertices),"keys",len(face.data.shape_keys.key_blocks))
def strand_mesh(o,X,names):          # hairs that follow the skin: fine threads with three sides
    n=len(o.data.curves); m=len(o.data.points)//n; P=X.reshape(n,m,3); r=np.empty(n*m,np.float32); o.data.points.foreach_get("radius",r); r=r.reshape(n,m,1); t=np.gradient(P,axis=1); t/=np.linalg.norm(t,axis=2,keepdims=True)+1e-12; a=np.cross(t,[.3,.2,.93]); a/=np.linalg.norm(a,axis=2,keepdims=True)+1e-12; b=np.cross(t,a); V=np.stack([P+(a*math.cos(f)+b*math.sin(f))*r for f in(0,2.094,4.189)],2).reshape(-1,3); g=np.arange(n*m*3).reshape(n,m,3); j=np.roll(g,-1,2); F=np.stack([g[:,:-1],j[:,:-1],j[:,1:],g[:,1:]],-1).reshape(-1,4); return V,F,np.repeat(np.arange(n*m),3)
LIM=json.load(open("limits.json"))
rename={"lash":"睫毛","brow":"眉毛","teeth":"牙齿","gums":"牙龈与舌","tear":"泪线","flesh":"泪阜"}
for o in soft:
    nm=next(v for k,v in rename.items() if o.name.startswith(k)); d={e:x[o] for e,(_,x) in D.items()}; mt=[m for m in o.data.materials]
    if o.type=="CURVES":
        V,F,i=strand_mesh(o,base[o],nm); k=mesh(nm,W(V),F,None); hm=Mat(nm,Base_Color=(.0065,.0055,.005),Roughness=.42,Specular_IOR_Level=.5); k.data.materials.append(hm.m); keys(k,{e:x[i] for e,x in d.items()},face); to(k,"须发" if nm=="眉毛" else "面容"); bpy.data.objects.remove(o)
    else:
        v=W(base[o]).astype(np.float32); o.matrix_world=Matrix.Identity(4); o.data.vertices.foreach_set("co",v.ravel()); o.data.update(); o.name=nm; keys(o,d,face); to(o,"面容")
say("lashes, brows, teeth")
# ---- root with its handles, a small skeleton for head and neck
root=bpy.data.objects.new("周瑜",None); root.empty_display_size=.3; coll("骨架").objects.link(root); root["看左右"]=0.; root["看上下"]=0.; root.id_properties_ui("看左右").update(min=-30.,max=30.,description="目光，度：正数看他的左边"); root.id_properties_ui("看上下").update(min=-25.,max=15.,description="目光，度：正数向上")
RG=np.load("rig.npz",allow_pickle=True); KEEP=[str(x) for x in RG["keep"]]; RK={n:i for i,n in enumerate(KEEP)}; side=lambda n:n[2:]+(".L" if n[:2]=="l_" else ".R" if n[:2]=="r_" else ""); BN=[side(n) if n!="root" else "root" for n in KEEP]; ar=bpy.data.armatures.new("骨骼"); rig=bpy.data.objects.new("骨骼",ar); coll("骨架").objects.link(rig); bpy.context.view_layer.objects.active=rig; rig.select_set(True); bpy.ops.object.mode_set(mode="EDIT"); z=HM[2,3]; y=HM[1,3]; P_,R_,T_=RG["P"].astype(float),RG["R"].astype(float),RG["tip"].astype(float)
for i,n in enumerate(BN):          # the bone lies along the joint; its Z is the hinge: fingers, elbow and knee bend about Z
    e=ar.edit_bones.new(n); e.head=P_[i]; d=R_[i][:,0]*(1 if (T_[i]-P_[i])@R_[i][:,0]>=0 else -1); l=max(np.linalg.norm(T_[i]-P_[i]),.018); e.tail=P_[i]+d*l; e.align_roll(Vector(R_[i][:,2]))
    if RG["par"][i]>=0: e.parent=ar.edit_bones[BN[RG["par"][i]]]
bpy.ops.object.mode_set(mode="OBJECT"); rig.parent=root; rig.show_in_front=True; ar.display_type="STICK"; [setattr(p,"rotation_mode","XYZ") for p in rig.pose.bones]
for nm,ks in(("躯干",("root","spine","neck","head")),("左臂",("clavicle.L","arm.L","wrist_twist.L","wrist.L")),("右臂",("clavicle.R","arm.R","wrist_twist.R","wrist.R")),("左手",("thumb","index","middle","ring","pinky")),("右手",("thumb","index","middle","ring","pinky")),("左腿",("leg.L","foot.L","ball.L")),("右腿",("leg.R","foot.R","ball.R"))):
    bc=ar.collections.new(nm); [bc.assign(q) for q in ar.bones if any(k in q.name for k in ks) and not(nm=="左手" and not q.name.endswith(".L")) and not(nm=="右手" and not q.name.endswith(".R"))]
def hang(o,k):          # weights of the skeleton on one thing
    w_,i_=RG["w_"+k],RG["i_"+k]; n_=len(w_); assert n_==len(o.data.vertices),(o.name,n_,len(o.data.vertices)); q_=np.round(w_*50).astype(int)
    for b_ in np.unique(i_):
        g_=o.vertex_groups.new(name=BN[b_]); x_=np.where(i_==b_,q_,0).max(1)
        for v_ in np.unique(x_[x_>0]): g_.add(np.flatnonzero(x_==v_).tolist(),v_/50,"REPLACE")
    m_=o.modifiers.new("骨骼","ARMATURE"); m_.object=rig; o.modifiers.move(len(o.modifiers)-1,0); o.parent=root
V=np.empty(len(face.data.vertices)*3,np.float32); face.data.vertices.foreach_get("co",V); V=V.reshape(-1,3); h=V[:,2]-z; jaw=np.interp(V[:,1]-y,[-.11,.0,.06],[-.095,-.045,-.035]); w1=S_((h-jaw+.030)/.055); w0=1-S_((h+.150)/.060)
for n,w in(("head",w1),("neck",(1-w1)*(1-w0)),("spine3",(1-w1)*w0)):
    g=face.vertex_groups.new(name=n); lv=np.round(w*40).astype(int)
    for k in range(1,41): i=np.flatnonzero(lv==k); len(i) and g.add(i.tolist(),k/40,"REPLACE")
m=face.modifiers.new("骨骼","ARMATURE"); m.object=rig; face.parent=root
def ride(o):          # goes with the head bone
    w=o.matrix_world.copy(); o.parent=rig; o.parent_type="BONE"; o.parent_bone="head"; bpy.context.view_layer.update(); o.matrix_world=w
bpy.context.view_layer.update()
for j,(o,c,P,b) in enumerate(H.EY):
    n="左眼" if b[0]>0 else "右眼"; o.name=n; c.name=n+"角膜"; w=HM@np.array(o["M"]).reshape(4,4)
    for k in(o,c): k.matrix_world=Matrix(w.tolist()); to(k,"面容"); ride(k)
    c.parent_type="OBJECT"; ww=c.matrix_world.copy(); c.parent=o; c.matrix_parent_inverse=o.matrix_world.inverted(); c.matrix_world=ww
    o.rotation_mode="XYZ"; bpy.context.view_layer.update(); b0=o.matrix_basis.copy(); o.rotation_mode="XYZ"; o.delta_rotation_euler=(0,0,0)
    # the turn is laid over the rest through a helper between bone and ball
    hp=bpy.data.objects.new(n+"转轴",None); hp.empty_display_size=.02; coll("骨架").objects.link(hp); hp.matrix_world=Matrix.Translation(o.matrix_world.translation); bpy.context.view_layer.update(); ride(hp); bpy.context.view_layer.update(); tw=hp.matrix_world.copy(); hp.matrix_parent_inverse=rig.matrix_world.inverted() if 0 else hp.matrix_parent_inverse
    tn=bpy.data.objects.new(n+"目光",None); tn.empty_display_size=.01; coll("骨架").objects.link(tn); tn.parent=hp; tn.matrix_parent_inverse=Matrix.Identity(4); bpy.context.view_layer.update(); L_=(hp.matrix_world.inverted()@Matrix.Translation(hp.matrix_world.translation)); tn.matrix_basis=L_; bpy.context.view_layer.update(); ax=bpy.data.objects.new(n+"轴",None); ax.empty_display_size=.01; coll("骨架").objects.link(ax); ax.parent=tn; ax.matrix_parent_inverse=Matrix.Identity(4); ax.rotation_mode="ZXY" if 0 else "XYZ"
    for i,(pr,k) in enumerate((("看上下",-1.),("看左右",1.))):
        dr=ax.driver_add("rotation_euler",0 if i==0 else 2).driver; v=dr.variables.new(); v.name="a"; v.targets[0].id=root; v.targets[0].data_path=f'["{pr}"]'; dr.expression=f"radians(a)*{k}"
    bpy.context.view_layer.update(); w=o.matrix_world.copy(); o.parent=ax; o.parent_type="OBJECT"; o.matrix_parent_inverse=Matrix.Identity(4); bpy.context.view_layer.update(); o.matrix_world=w
kb=face.data.shape_keys.key_blocks          # lids go with the gaze
for e in list(kb.keys()):
    if e.startswith(("eyeLookDown","eyeLookUp")):
        dr=kb[e].driver_add("value").driver; v=dr.variables.new(); v.name="a"; v.targets[0].id=root; v.targets[0].data_path='["看上下"]'; dr.expression="min(max(-a/28,0),1)" if "Down" in e else "min(max(a/25,0),1)"
for o in M.hr.o: to(o,"须发" if o.type=="CURVES" else "发冠"); bpy.context.view_layer.update(); ride(o)
for o in bpy.data.objects:
    if o.name in("睫毛","眉毛","牙齿","牙龈与舌","泪线","泪阜") or o.name.split(".")[0] in rename.values(): ride(o)
PT=dict(iron="铁札甲",cord="铁札甲",rivet="铁札甲",leather="皮带与护臂",brass="皮带与护臂",bodice="战袍",skirt="战袍",collarL="战袍",collarR="战袍",whiteL="战袍",whiteR="战袍",shirt="战袍",handL="双手",handR="双手",bootL="皮靴",bootR="皮靴",soleL="皮靴",soleR="皮靴")
CN=dict(iron="甲片",cord="编绳",rivet="铆钉",leather="皮革",brass="铜件",bodice="上衣",skirt="袍摆",collarL="左襟",collarR="右襟",whiteL="中衣左领",whiteR="中衣右领",shirt="中衣",handL="左手",handR="右手",bootL="左靴",bootR="右靴",soleL="左靴底",soleR="右靴底",trousers="裤")
for o in list(bpy.data.objects):
    k=o.name.split(".")[0]
    if k in PT:
        to(o,PT[k]); o.name=CN[k]
        if k=="shirt": o.parent=root; g_=o.vertex_groups.new(name="spine3"); g_.add(list(range(len(o.data.vertices))),1.,"REPLACE"); m_=o.modifiers.new("骨骼","ARMATURE"); m_.object=rig
        else: hang(o,k)
    elif k=="trousers": to(o,"战袍"); o.name="裤"; hang(o,"trousers")
import swordmat; Z_=np.load("act_two.npz"); SO,SL,SLV,SLP=swordmat.build(fz); MS=Matrix(np.load("sword0.npy").tolist())
bpy.context.view_layer.objects.active=rig; rig.hide_set(False); rig.select_set(True); bpy.ops.object.mode_set(mode="EDIT"); eb=ar.edit_bones.new("sword"); eb.head=MS@Vector((.365,0,0)); eb.tail=MS@Vector((.90,0,0)); eb.align_roll(MS.to_3x3()@Vector((0,0,1))); eb.parent=ar.edit_bones["root"]; bpy.ops.object.mode_set(mode="OBJECT"); rig.pose.bones["sword"].rotation_mode="XYZ"
def solid(o,b): g_=o.vertex_groups.new(name=b); g_.add(list(range(len(o.data.vertices))),1.,"REPLACE"); m_=o.modifiers.new("骨骼","ARMATURE"); m_.object=rig; o.parent=root
for o in SO: o.matrix_world=MS; solid(o,"sword"); to(o,"佩剑")
solid(SL,"root"); to(SL,"佩剑"); BNS=BN+["sword"]
bd=mesh("身体（衣内）",RG["BV"].astype(float),RG["BF"],Mat("body skin",Base_Color=(.53,.33,.25),Roughness=.5,Subsurface_Weight=.5,Subsurface_Scale=.002)); hang(bd,"body"); to(bd,"身体"); bd.hide_render=True; bd.hide_set(True)
for n_,(lo_,hi_) in LIM.items():
    if n_ in rig.pose.bones: c_=rig.pose.bones[n_].constraints.new("LIMIT_ROTATION"); c_.owner_space="LOCAL"; c_.use_limit_z=True; c_.min_z,c_.max_z=lo_,hi_
left=[o.name for o in sc.collection.objects]; print("left over",left); [bpy.data.objects.remove(bpy.data.objects[n]) for n in left]
bpy.context.view_layer.update(); print("PARTS",{c.name:[o.name for o in c.objects][:12] for c in bpy.data.collections if c.objects},flush=True); sc.world=None
txt=bpy.data.texts.new("使用说明"); txt.write(open("note.txt").read())
def action(name,G,root0=None,sw=None):          # a movement kept in the file
    from mathutils import Matrix as Mx; rest={n:np.array(ar.bones[n].matrix_local) for n in BN}; par=[RG["par"][i] for i in range(len(BN))]; N=len(G); act=bpy.data.actions.new(name); act.use_fake_user=True; rig.animation_data_create(); rig.animation_data.action=act; E_=np.zeros((N,len(BN),3)); L_=np.zeros((N,3)); last=[None]*len(BN)
    for f in range(N):
        W_=[np.r_[G[f,i],[[0,0,0,1.]]]@rest[n] for i,n in enumerate(BN)]
        for i,n in enumerate(BN):
            p=par[i]; l_=np.linalg.inv(rest[n])@W_[i] if p<0 else np.linalg.inv(np.linalg.inv(rest[BN[p]])@rest[n])@(np.linalg.inv(W_[p])@W_[i]); m_=Mx(l_.tolist()); e_=m_.to_euler("XYZ",last[i]) if last[i] else m_.to_euler("XYZ"); last[i]=e_; E_[f,i]=e_[:]
            if p<0: L_[f]=m_.translation[:]
    t_=np.arange(1,N+1,dtype=float)
    def cv(path,k,v): c_=act.fcurves.new(path,index=k); c_.keyframe_points.add(N); c_.keyframe_points.foreach_set("co",np.c_[t_,v].ravel()); c_.update()
    for i,n in enumerate(BN): [cv(f'pose.bones["{n}"].rotation_euler',k,E_[:,i,k]) for k in range(3)]
    [cv('pose.bones["root"].location',k,L_[:,k]) for k in range(3)]
    if sw is not None:
        rs=np.array(ar.bones["sword"].matrix_local); rr=rest["root"]; i0=np.linalg.inv(np.array(MS)); e1=[]; l1=[]; la=None
        for f in range(N): W0=np.r_[G[f,BN.index("root")],[[0,0,0,1.]]]@rr; Ws=sw[f]@i0@rs; m_=Mx((np.linalg.inv(np.linalg.inv(rr)@rs)@(np.linalg.inv(W0)@Ws)).tolist()); la=m_.to_euler("XYZ",la) if la else m_.to_euler("XYZ"); e1.append(la[:]); l1.append(m_.translation[:])
        e1,l1=np.array(e1),np.array(l1); [cv('pose.bones["sword"].rotation_euler',k,e1[:,k]) for k in range(3)]; [cv('pose.bones["sword"].location',k,l1[:,k]) for k in range(3)]
    print("ACTION",name,N,flush=True)
for nm_,f_ in(("走路","act_walk.npz"),("作揖与指点","act_two.npz")): z_a=np.load(f_); action(nm_,z_a["G"][int(z_a["lead"]):].astype(float),None,z_a["sword"][int(z_a["lead"]):].astype(float))
rig.animation_data.action=None; [setattr(p,"matrix_basis",Matrix.Identity(4)) for p in rig.pose.bones]; bpy.context.view_layer.update()
try: bpy.ops.file.pack_all()
except RuntimeError as e: print("pack",str(e)[:200])
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(O+"/model.blend"),compress=True); say("BLEND",round(os.path.getsize(O+"/model.blend")/1e6,1),"MB")
# ---- the small copy for the page
sys.path.insert(0,os.path.abspath("benchlib")); import bench; rng=np.random.default_rng(2); dg=bpy.context.evaluated_depsgraph_get(); Vs,Fs=[],[]; n0=0
for o in [q for q in bpy.data.objects if q.type=="CURVES"]:
    P=co(o); A=np.array(o.matrix_world); P=P@A[:3,:3].T+A[:3,3]; n=len(o.data.curves); m_=len(P)//n; P=P.reshape(n,m_,3); k={"hair":.075,"knot":.03,"side":.25}.get(o.name.split(".")[0],0.)
    if not k: continue
    i=rng.choice(n,int(k*n),replace=False); S=P[i][:,np.linspace(0,m_-1,9).round().astype(int)]; t=np.gradient(S,axis=1); c=np.array([0,HM[1,3],HM[2,3]+.05]); sd=np.cross(t,S-c); sd/=np.linalg.norm(sd,axis=-1,keepdims=True)+1e-9; w=.0017*np.array([1.]*7+[.8,.4])[None,:,None]; Q=np.stack([S-sd*w/2,S+sd*w/2],2).reshape(len(i),-1,3); qd=np.array([[2*j,2*j+1,2*j+3,2*j+2] for j in range(8)]); Fs.append((qd[None]+np.arange(len(i))[:,None,None]*18+n0).reshape(-1,4)); Vs.append(Q.reshape(-1,3)); n0+=len(i)*18
o=mesh("发丝",np.concatenate(Vs),np.concatenate(Fs),Mat("hair band",Base_Color=(.012,.0095,.0085),Roughness=.5)); to(o,"须发"); [bpy.data.objects.remove(q) for q in list(bpy.data.objects) if q.type=="CURVES" or (q.type=="MESH" and "角膜" in q.name)]
for q in list(bpy.data.objects):
    if q.type=="MESH":
        for m in list(q.modifiers): m.type=="ARMATURE" and q.modifiers.remove(m)
        if q.data.shape_keys: q.shape_key_clear()
        w=q.matrix_world.copy(); q.parent=None; q.matrix_world=w
[bpy.data.objects.remove(q) for q in list(bpy.data.objects) if q.type in("EMPTY","ARMATURE") or q.name.startswith("身体")]; bpy.context.view_layer.update(); info=bench.web(O+"/web.glb"); P=bench._corners(); info.update(size=[round(float(x),2) for x in np.ptp(P,axis=0)],parts=["面容","须发","发冠","铁札甲","战袍","皮带与护臂","双手","皮靴","佩剑"],expressions=53,bones=len(KEEP)+1,blend_mb=round(os.path.getsize(O+"/model.blend")/1e6,1)); json.dump(info,open(O+"/info.json","w"),ensure_ascii=False,default=str); say("WEB",str(info)[:400])
