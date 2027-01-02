"""move.py : our man moved by the joints of MHR. solve(targets) finds a pose inside the limits of a human body; follow(clip) lays recorded motion on him.
  G (frames, bones, 3x4) moves every bone from the bind stand; skin(thing, G) moves what hangs on them"""
import sys,json,math,os; sys.path.insert(0,"/home/ec2-user/lab/mhr"); from mh import *
T_=lambda a:torch.tensor(np.asarray(a),dtype=torch.float32); g_=np.load("/home/ec2-user/lab/zr/rig.npz",allow_pickle=True); keep=[str(x) for x in g_["keep"]]; K={n:i for i,n in enumerate(keep)}; KP=g_["par"]; RB,PB=T_(g_["R"]),T_(g_["P"]); AX=T_([[1.,0,0],[0,0,-1],[0,1,0]]); sel=[JN.index(n) for n in keep]; C=M.character_torch; lim=C.parameter_limits
body=np.load("/home/ec2-user/lab/zr/body.npz",allow_pickle=True); rl=np.load("/home/ec2-user/lab/zr/relsk.npz"); BIND=torch.zeros(204)
for n,v in zip(body["names"],body["th"]): BIND[PN.index(str(n))]=float(v)
for n,v in zip(rl["names"],rl["val"]):
    for s in("l_","r_"): BIND[PN.index(s+str(n))]=float(v)
LO,HI=torch.full((204,),-9.),torch.full((204,),9.)
for i,a,b in zip(R["limit_parameter_index"],R["limit_min"],R["limit_max"]):
    if i<204: LO[i],HI[i]=float(a),float(b)
LO[:6]=-1e3; HI[:6]=1e3; LO=torch.minimum(LO,BIND); HI=torch.maximum(HI,BIND); FREE=[i for i in range(136) if "flexible" not in PN[i] and "_rx" not in PN[i].replace("root_rx","").replace("clavicle_rx","").replace("thumb1_rx","")]
def q2m(q): x,y,z,w=q.unbind(-1); return torch.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],-1).reshape(*q.shape[:-1],3,3)
def model(th): jp=C.model_parameters_to_joint_parameters(torch.cat([th,torch.zeros(len(th),117)],1)); s=C.joint_parameters_to_skeleton_state(jp); return AX@q2m(s[:,sel,3:7]),(s[:,0 if 0 else JN.index("root"),:3]/100)@AX.T
with torch.no_grad():
    Rm,rp0=model(BIND[None]); Rm=Rm[0]; loc=torch.stack([Rm[i] if KP[i]<0 else Rm[KP[i]].T@Rm[i] for i in range(len(keep))]); my=torch.stack([RB[i] if KP[i]<0 else RB[KP[i]].T@RB[i] for i in range(len(keep))]); COR=loc.transpose(1,2)@my; OFF=torch.stack([PB[i] if KP[i]<0 else RB[KP[i]].T@(PB[i]-PB[KP[i]]) for i in range(len(keep))])
def fk(th):
    """parameters -> world axes and places of the bones of our man"""
    Rw,rp=model(th); Rs,Ps=[],[]
    for i in range(len(keep)):
        p=KP[i]
        if p<0: Rs.append(Rw[:,i]@COR[i]); Ps.append(OFF[i]+rp-rp0)
        else: Rs.append(Rs[p]@(Rw[:,p].transpose(1,2)@Rw[:,i])@COR[i]); Ps.append(Ps[p]+(Rs[p]@OFF[i]))
    return torch.stack(Rs,1),torch.stack(Ps,1)
def mats(th):
    with torch.no_grad(): Rw,P=fk(th); D=Rw@RB.transpose(1,2)[None]; return torch.cat([D,(P-(D@PB[...,None])[...,0])[...,None]],-1).numpy(),Rw.numpy(),P.numpy()
def skin(k,V,G): 
    w,i=g_["w_"+k],g_["i_"+k]; Q=np.einsum("nk,nkij->nij",w,G[i]); return np.einsum("nij,nj->ni",Q[:,:,:3],V)+Q[:,:,3]
def setp(d,th=None): th=BIND.clone() if th is None else th.clone(); [th.__setitem__(PN.index(a),float(b)) for a,b in d.items()]; return th
HAND=dict(fist=dict(index1_rz=1.25,index2_rz=1.5,index3_rz=.95,middle1_rz=1.3,middle2_rz=1.5,middle3_rz=.95,ring1_rz=1.32,ring2_rz=1.5,ring3_rz=.95,pinky1_rz=1.35,pinky2_rz=1.45,pinky3_rz=.9,index1_ry=0,ring1_ry=.05,pinky1_ry=.10,thumb0_rz=.25,thumb0_ry=-.45,thumb1_rz=.45,thumb2_rz=.75,thumb3_rz=.75),
  point=dict(index1_rz=.05,index2_rz=.08,index3_rz=.05,middle1_rz=1.05,middle2_rz=1.45,middle3_rz=.8,ring1_rz=1.15,ring2_rz=1.5,ring3_rz=.8,pinky1_rz=1.2,pinky2_rz=1.4,pinky3_rz=.8,thumb0_rz=.25,thumb0_ry=-.35,thumb1_rz=.35,thumb2_rz=.55,thumb3_rz=.5),
  flat=dict(index1_rz=.08,index2_rz=.12,index3_rz=.06,middle1_rz=.08,middle2_rz=.12,middle3_rz=.06,ring1_rz=.10,ring2_rz=.14,ring3_rz=.07,pinky1_rz=.12,pinky2_rz=.14,pinky3_rz=.07,index1_ry=-.05,ring1_ry=.06,pinky1_ry=.12,thumb0_rz=.25,thumb0_ry=-.10,thumb1_rz=.15,thumb2_rz=.15,thumb3_rz=.1),
  cup=dict(index1_rz=.75,index2_rz=.62,index3_rz=.25,middle1_rz=.80,middle2_rz=.62,middle3_rz=.25,ring1_rz=.85,ring2_rz=.62,ring3_rz=.25,pinky1_rz=.9,pinky2_rz=.6,pinky3_rz=.25,index1_ry=-.04,ring1_ry=.06,pinky1_ry=.12,thumb0_rz=.30,thumb0_ry=-.25,thumb1_rz=.25,thumb2_rz=.3,thumb3_rz=.2))
def hands(l=None,r=None): return {s+a:b for s,h in(("l_",l),("r_",r)) if h for a,b in HAND[h].items()}
def solve(tg,start=None,fixed={},it=260,stay=.25,verbose=""):
    """tg: [(bone, 'at', xyz, weight) | (bone, 'dir', own axis xyz, world direction, weight)]; feet stay unless told"""
    th0=setp(fixed,start); fr=torch.tensor([i for i in FREE if PN[i] not in fixed]); x=th0[fr].clone().requires_grad_(True); op=torch.optim.Adam([x],lr=.04); rw=T_([(.02 if any(t in PN[i] for t in("uparm","elbow","lowarm","knee","upleg")) else .004 if "root_t" in PN[i] else .10 if "clavicle" in PN[i] else .15) for i in fr])
    for k in range(it):
        if k==int(it*.7): op.param_groups[0]["lr"]=.012
        th=th0.index_put((fr,),x); Rw,P=fk(th[None]); loss=(rw*(x-BIND[fr])**2).sum()*stay*4+20*(torch.relu(LO-th)**2+torch.relu(th-HI)**2).sum()
        for t in tg:
            b=K[t[0]]; loss=loss+(((P[0,b]-T_(t[2]))**2).sum()*t[3]*400 if t[1]=="at" else (1-(Rw[0,b]@T_(t[2])*T_(np.array(t[3])/np.linalg.norm(t[3]))).sum())*t[4]*2)
        op.zero_grad(); loss.backward(); op.step()
    th=th0.index_put((fr,),x).detach(); Rw,P=fk(th[None]); verbose and print(verbose,round(loss.item(),3),{t[0]+"/"+t[1]:(round(float((P[0,K[t[0]]]-T_(t[2])).norm()*1000)) if t[1]=="at" else round(math.degrees(math.acos(float((Rw[0,K[t[0]]]@T_(t[2])*T_(np.array(t[3])/np.linalg.norm(t[3]))).sum().clamp(-1,1)))))) for t in tg},flush=True); return th
FEET=[(s+b,"at",PB[K[s+b]].numpy(),3.) for s in("l_","r_") for b in("foot","ball")]
