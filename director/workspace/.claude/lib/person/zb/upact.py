import sys,os; sys.path.insert(0,os.getcwd()); from bk import *; import numpy as np
RG=np.load("rig.npz",allow_pickle=True); KEEP=[str(x) for x in RG["keep"]]; side=lambda n:n[2:]+(".L" if n[:2]=="l_" else ".R" if n[:2]=="r_" else ""); BN=[side(n) if n!="root" else "root" for n in KEEP]; rig=bpy.data.objects["骨骼"]; ar=rig.data; rig.animation_data_create(); rig.animation_data.action=None; [bpy.data.actions.remove(a) for a in list(bpy.data.actions) if a.name.startswith(("走路","行礼","作揖"))]
def action(name,G,root0=None):          # a movement kept in the file
    from mathutils import Matrix as Mx; rest={n:np.array(ar.bones[n].matrix_local) for n in BN}; par=[RG["par"][i] for i in range(len(BN))]; N=len(G); act=bpy.data.actions.new(name); act.use_fake_user=True; rig.animation_data_create(); rig.animation_data.action=act; E_=np.zeros((N,len(BN),3)); L_=np.zeros((N,3)); last=[None]*len(BN)
    for f in range(N):
        W_=[np.r_[G[f,i],[[0,0,0,1.]]]@rest[n] for i,n in enumerate(BN)]
        for i,n in enumerate(BN):
            p=par[i]; l_=np.linalg.inv(rest[n])@W_[i] if p<0 else np.linalg.inv(np.linalg.inv(rest[BN[p]])@rest[n])@(np.linalg.inv(W_[p])@W_[i]); m_=Mx(l_.tolist()); e_=m_.to_euler("XYZ",last[i]) if last[i] else m_.to_euler("XYZ"); last[i]=e_; E_[f,i]=e_[:]
            if p<0: L_[f]=m_.translation[:]
    t_=np.arange(1,N+1,dtype=float)
    def cv(path,k,v): c_=act.fcurves.new(path,index=k); c_.keyframe_points.add(N); c_.keyframe_points.foreach_set("co",np.c_[t_,v].ravel()); c_.update()
    for i,n in enumerate(BN): [cv(f'pose.bones["{n}"].rotation_euler',k,E_[:,i,k]) for k in range(3)]
    [cv('pose.bones["root"].location',k,L_[:,k]) for k in range(3)]; print("ACTION",name,N,flush=True)
for nm_,f_ in(("走路","act_walk.npz"),("作揖与指点","act_two.npz")): z_a=np.load(f_); action(nm_,z_a["G"][int(z_a["lead"]):].astype(float))
rig.animation_data.action=None; [setattr(p,"matrix_basis",Matrix.Identity(4)) for p in rig.pose.bones]; bpy.context.view_layer.update()
t=bpy.data.texts["使用说明"]; t.clear(); t.write(open("note.txt").read()); bpy.ops.wm.save_mainfile(compress=True); print("SAVED",[a.name for a in bpy.data.actions])
