"""fitb.py : the MHR body (real scans) laid into the stand of our man: same height, same joints -> body.npz (skin, joints with their axes, weights, parameters)"""
import sys,json,time; sys.path.insert(0,"/home/ec2-user/lab/mhr"); from mh import *; T0=time.time(); I=JN.index
s=np.load("../zb/d/stand.npz"); B=[str(b) for b in s["bones"]]; P={b:s["P"][i].astype(float) for i,b in enumerate(B)}; HM=s["HM"].astype(float); hd=np.load("../zb/d/hands.npz")
c=lambda p:np.array([p[0],p[2],-p[1]])          # ours (x left, y back, z up) -> MHR (x left, y up, z to the front)
v,j=run(); print("tall",np.ptp(v[:,1]).round(3),"left x",j[I("l_uparm")][0]>0,"front",v[np.argmax(v[:,2])].round(2)); print({n:j[I(n)].round(3).tolist() for n in("root","l_upleg","l_lowleg","l_foot","l_ball","c_spine0","c_spine1","c_spine2","c_spine3","c_neck","c_head","l_clavicle","l_uparm","l_lowarm","l_wrist","c_head_null","l_eye")})
tg={}
for S,m in((".L","l_"),(".R","r_")): tg.update({m+"upleg":(P["upperleg01"+S]*.5+P["upperleg02"+S]*.5,1.),m+"lowleg":(P["lowerleg01"+S],2.),m+"foot":(P["foot"+S],3.),m+"uparm":(P["upperarm01"+S],2.),m+"lowarm":(P["lowerarm01"+S],3.),m+"wrist":(P["wrist"+S],6.)})
b=(s if "ball" in s.files else np.load("../zy2/d/bald_2_head.npz"))["ball"].astype(float); W=lambda p:HM[:3,:3]@(np.asarray(p)/1000)+HM[:3,3]; eyes=sorted([W(x[:3]) for x in b],key=lambda p:-p[0]); tg["l_eye"]=(eyes[0],4.); tg["r_eye"]=(eyes[1],4.); tg["c_neck"]=(P["neck01"]+[0,0,-.03],1.)
ja=[I(k) for k in tg]; jt=torch.tensor(np.array([c(v_[0]) for v_ in tg.values()]),dtype=torch.float32); jw=torch.tensor([v_[1] for v_ in tg.values()])
pose=[n for n in PN[:136] if "flexible" not in n and not any(t in n for t in("thumb","index","middle","ring","pinky"))]; scl=[n for n in PN if n in("scale_spine_length","scale_neck_length","scale_shoulder_width","scale_uparms","scale_lowarms","scale_hip_width","scale_uplegs","scale_lowlegs","scale_ankle_height","scale_foot_length","scale_hip_height")]; names=pose+scl; ix=torch.tensor([PN.index(n) for n in names]); th=torch.zeros(len(names),requires_grad=True); idt=torch.zeros(45,requires_grad=True); tr=torch.tensor(np.zeros(3),dtype=torch.float32,requires_grad=True); rw=torch.tensor([.02 if n in pose else .25 for n in names]); rw[[names.index(n) for n in names if "twist" in n or "lean" in n or n.startswith("root_r")]]=.15
T32=lambda a:torch.tensor(a,dtype=torch.float32)
def fwd(th_=None,corr=True):
    p=torch.zeros(1,204).index_put((torch.zeros(len(ix),dtype=torch.long),ix),th if th_ is None else th_); v,s_=M(idt[None],p,None,apply_correctives=corr); return v[0]/100+tr,s_[0]
op=torch.optim.Adam([dict(params=[th],lr=.03),dict(params=[idt],lr=.03),dict(params=[tr],lr=.01)]); sole=c([0,0,.028])[1]; lowf=None
from scipy.spatial import cKDTree
MB=np.stack([s["B"][:,0],s["B"][:,2],-s["B"][:,1]],1).astype(float); MF=s["bf"]; e_=np.cross(MB[MF[:,2]]-MB[MF[:,0]],MB[MF[:,3]]-MB[MF[:,1]]); MN=np.stack([np.bincount(MF.ravel(),np.repeat(e_[:,c_],4),len(MB)) for c_ in range(3)],1); MN/=np.linalg.norm(MN,axis=1,keepdims=True)+1e-12; kb=cKDTree(MB); rgn=[j_ for j_,n_ in enumerate(JN) if any(t_ in n_ for t_ in("spine","upleg","lowleg","root","uparm","lowarm"))]; zone=np.flatnonzero((np.isin(SI,rgn)*SW).sum(1)>.8)[::4]; zt=torch.tensor(zone); MN*=np.sign((MN*(MB-MB.mean(0)))[np.abs(MB[:,1]-1.2)<.1].sum()); print("surface points",len(zone))
for it in range(460):
    if it==340: [g.__setitem__("lr",g["lr"]*.3) for g in op.param_groups]
    v,sk=fwd(corr=it>300); j=sk[:,:3]/100+tr; e=((j[ja]-jt)**2).sum(1); loss=(e*jw).sum()*1e4*.2+(rw*th**2).sum()*3+.02*(idt**2).sum()+((v[:,1].min()-sole)**2)*1e4; 
    if it>=130:
        if it%15==0 or it==130: q_=v.detach().numpy()[zone].astype(float); _,ii=kb.query(q_); pt,nt=T32(MB[ii]),T32(MN[ii])
        gap=((v[zt]-pt)*nt).sum(1); loss=loss+torch.clamp(gap.abs(),max=.03).mean()*260+torch.relu(gap+.001).mean()*420
    op.zero_grad(); loss.backward(); op.step()
    if it%90==0 or it==459: print(it,round(loss.item(),3),"mm",{k:int(x) for k,x in zip(tg,(e.detach().sqrt()*1000).numpy())},"low",round(float(v[:,1].min()),3),round(time.time()-T0),"s","" if it<130 else ("gap mm",(gap.detach().abs().median()*1000).item(),"outside",(gap>.003).float().mean().item()),flush=True)
v,sk=fwd(); v,sk=v.detach().numpy(),sk.detach().numpy(); print("tall",np.ptp(v[:,1]).round(3),{n:round(float(a),2) for n,a in zip(names,th.detach()) if abs(a)>.08}); np.savez("body.npz",v=v,f=F,sk=sk,tr=tr.detach().numpy(),names=names,th=th.detach().numpy(),ident=idt.detach().numpy(),JN=JN,si=SI,sw=SW,par=R["joint_parents"])
