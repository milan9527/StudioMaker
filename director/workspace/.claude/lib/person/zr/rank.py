import glob,sys,numpy as np; from bvh import read; from concurrent.futures import ProcessPoolExecutor as X
idx={}
def one(f):
    try: nm,par,off,P,R,fps=read(f)
    except Exception as e: return f,str(e)
    I=nm.index; cm=any("LeftUpLeg" in n for n in nm) and "LHipJoint" in nm; s=5.6444 if "cmu/" in f else 1.; k=max(int(fps/30),1); P=P[::k]*s; R=R[::k]; n={k_:next((I(c) for c in v if c in nm),None) for k_,v in dict(hip=("Hips",),lu=("LeftUpLeg","LeftHip"),ru=("RightUpLeg","RightHip"),lf=("LeftFoot","LeftAnkle"),rf=("RightFoot","RightAnkle"),ch=("Spine1","Chest3","Chest4","Chest2"),hd=("Head",),ls=("LeftArm","LeftShoulder"),rs=("RightArm","RightShoulder")).items()}
    if n["lf"] is None: return f,str(nm)
    hp=(P[:,n["lu"]]+P[:,n["ru"]])/2; v=np.linalg.norm(np.gradient(hp[:,[0,2]],axis=0),axis=1)*30; best=None; W=84
    for a in range(0,max(len(P)-W,1),10):
        q=slice(a,a+W); h=hp[q]; 
        if len(h)<W: break
        d=h[-1,[0,2]]-h[0,[0,2]]; L=np.linalg.norm(d); sp=L/(W/30)
        if sp<70 or sp>150: continue
        d/=L; sd=np.array([-d[1],d[0]]); t=np.arange(W); det=lambda x:x-np.polyval(np.polyfit(t,x,1),t); sh=P[q][:,n["ls"]]-P[q][:,n["rs"]]; roll=np.degrees(np.arctan2(sh[:,1],np.linalg.norm(sh[:,[0,2]],axis=1))); tr=(P[q][:,n["ls"]]+P[q][:,n["rs"]])/2-h; lean=np.degrees(np.arctan2(tr[:,[0,2]]@sd,tr[:,1])); fw=np.degrees(np.arctan2(tr[:,[0,2]]@d,tr[:,1])); pel=P[q][:,n["lu"]]-P[q][:,n["ru"]]; yaw=np.degrees(np.unwrap(np.arctan2(pel[:,0],pel[:,2]))); m=dict(a=a*k,sp=sp,lat=np.ptp(det(h[:,[0,2]]@sd)),up=np.ptp(det(h[:,1])),lean=np.ptp(lean),fw=fw.mean(),shoulder=np.ptp(roll),turn=np.ptp(yaw),head=np.ptp(det(P[q][:,n["hd"]][:,[0,2]]@sd)),sw=abs(v[a:a+W].std())); c=m["lat"]/5+m["lean"]/5+m["head"]/5+m["shoulder"]/5+m["turn"]/12+abs(m["fw"]-1)/5+abs(sp-110)/60
        if best is None or c<best[0]: best=(c,m)
    return f,best
if __name__=="__main__":
    F=sorted(glob.glob("cmu/*.bvh"))+sorted(glob.glob("st/**/*_FW.bvh",recursive=True)); r=[x for x in X(7).map(one,F)]; bad=[x for x in r if not isinstance(x[1],tuple)]; r=sorted([x for x in r if isinstance(x[1],tuple)],key=lambda x:x[1][0]); print(len(r),"bad",bad[:3]); [print(f.split("/")[-1],round(c,2),{k:round(float(v),1) for k,v in m.items()}) for f,(c,m) in r[:26]]; [print("*",f.split("/")[-1],round(c,2),{k:round(float(v),1) for k,v in m.items()}) for f,(c,m) in r if "st/" in f or "16_3" in f]
