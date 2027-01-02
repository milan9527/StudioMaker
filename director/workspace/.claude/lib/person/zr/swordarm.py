"""swordarm.py NAME : the sword at his left side and the left hand that holds the scabbard below the guard (左手按剑) -> act_NAME.npz gets sword (4x4 per frame), th, G, P anew"""
from move import *; from wear import Wear,Z0,YC,NB as NPH; from scipy.ndimage import gaussian_filter1d as gf1; sys.path.insert(0,"."); import rig as RG
nm=sys.argv[1]; z=dict(np.load(f"act_{nm}.npz")); G=z["G"].astype(float); th=z["th"].copy(); N=len(G); L=int(z["lead"]); w=Wear("rig.npz","../zb/d/"); S5=lambda x:np.clip(x,0,1)**3*(np.clip(x,0,1)*(6*np.clip(x,0,1)-15)+10); f=np.arange(N)
# ---- the sword: its slide hangs on the strap, 12 degrees behind his side; hilt forward and up
PH=math.radians(13.); S0=.365; e=np.array([math.cos(PH),math.sin(PH),0.]); bk=np.array([-math.sin(PH),math.cos(PH),0.]); r0=np.interp(PH/(2*np.pi)*NPH,np.arange(NPH),w.r0); HOOK=np.array([0,YC,.962])+e*(r0+.026); beta=math.radians(37.)
def sword(R,a,lean):
    """R: hips; a: how far the skirt is pushed out there; lean: the forward lean of the hips, of which the hanging sword takes only a part"""
    b=beta+lean*.55; s=-np.array([0,0,1.])*math.cos(b)+bk*math.sin(b); o=e*math.cos(a)+np.array([0,0,1.])*math.sin(a)*0; al=.07+.45*a; s=s*math.cos(al)+e*math.sin(al); v=e-s*(e@s); v/=np.linalg.norm(v); u=np.cross(v,s); u*=np.sign(-u@bk) or 1; M=np.eye(4); M[:3,0]=s; M[:3,1]=u; M[:3,2]=v if np.linalg.det(np.stack([s,u,v],1))>0 else v; M[:3,3]=HOOK+e*(.5*a*.06)-s*S0; o=np.eye(4); o[:3,:3]=R[:,:3]; o[:3,3]=R[:,3]; return o@M
fl=np.array([np.interp([PH/(2*np.pi)*NPH+k for k in(-3,0,3)],np.arange(NPH),x).mean() for x in z["flap"]]); fl=gf1(np.clip(fl,0,None),2.); lean=np.arcsin(np.clip(-G[:,0,1,2],-1,1)); lean=gf1(lean,2.5); SW=np.stack([sword(G[i,0],fl[i],lean[i]) for i in range(N)])
# ---- the hand: palm to the body, fingers forward and down round the scabbard, thumb at the guard
hold=S5((f-3)/22.) if nm=="walk" else S5((f-3)/22.)*(1-S5((f-L-6)/20.))+S5((f-L-136)/26.)
s_,u_,v_=SW[:,:3,0],SW[:,:3,1],SW[:,:3,2]; c=SW[:,:3,3]+s_*.258; al=un_(u_) if 0 else u_; x_=al*1.; y_=-v_; Rh=np.stack([x_,y_,np.cross(x_,y_)],-1); R0=RB.numpy(); k=K["l_wrist"]
if np.linalg.det(Rh[0])*np.linalg.det(R0[k])<0: Rh[:,:,2]*=-1
tp=c-x_*.094+v_*.036-s_*.006; 
with torch.no_grad(): Rw,P=fk(T_(th))
Rw,P=Rw.numpy().astype(float),P.numpy().astype(float); pos=P[:,k]*(1-hold[:,None])+tp*hold[:,None]; bul=4*hold*(1-hold); pos+=bul[:,None]*np.array([.045,-.02,0]); Ro=np.stack([RG.slerp(Rw[i,k],Rh[i],np.array(hold[i])) for i in range(N)])
GR=dict(index1_rz=.95,index2_rz=1.05,index3_rz=.55,middle1_rz=1.0,middle2_rz=1.08,middle3_rz=.55,ring1_rz=1.02,ring2_rz=1.08,ring3_rz=.55,pinky1_rz=1.02,pinky2_rz=1.05,pinky3_rz=.55,index1_ry=-.02,ring1_ry=.05,pinky1_ry=.10,thumb0_rz=.15,thumb0_ry=-.30,thumb1_rz=.10,thumb2_rz=.25,thumb3_rz=.20)
for n_,v in GR.items(): i=PN.index("l_"+n_); th[:,i]+=(v-th[:,i])*hold
fr=torch.tensor([PN.index("l_"+n) for n in("uparm_twist","uparm_ry","uparm_rz","elbow_bend","lowarm_twist","wrist_ry","wrist_rz","clavicle_ry","clavicle_rz")]); x0=T_(th); idx=(torch.arange(N)[:,None].expand(-1,len(fr)),fr[None].expand(N,-1)); b0=x0[:,fr].clone(); x=b0.clone().requires_grad_(True); op=torch.optim.Adam([x],lr=.03); reg=T_([.02]*7+[3.,3.]); tP,tR=T_(pos),T_(Ro); sp3=K['c_spine3']; r_sh=T_((R0[sp3].T@(PB.numpy()[K['l_uparm']]-PB.numpy()[sp3]))+np.array([0,0,.003])@R0[sp3]); el=T_(P[:,K["l_lowarm"]]*(1-hold[:,None])+(P[:,K["l_uparm"]]+np.array([.095,.135,-.215])*1.)*hold[:,None]); H=T_(hold)
for it in range(460):
    if it==320: op.param_groups[0]["lr"]=.008
    t=x0.index_put(idx,x); R_,P_=fk(t); loss=(((torch.einsum('nij,ni->nj',R_[:,sp3],P_[:,K['l_uparm']]-P_[:,sp3])-r_sh)**2).sum(1)*H).mean()*20000+((P_[:,k]-tP)**2).sum(1).mean()*4000+((R_[:,k]-tR)**2).sum((1,2)).mean()*4+(((P_[:,K["l_lowarm"]]-el)**2).sum(1)*H).mean()*40+(reg*(x-b0)**2).sum(1).mean()*.3+20*(torch.relu(LO-t)**2+torch.relu(t-HI)**2).sum(1).mean()+((x[2:]-2*x[1:-1]+x[:-2])**2).sum(1).mean()*40; op.zero_grad(); loss.backward(); op.step()
t=t.detach().numpy(); G2,_,P2=mats(T_(t)); d=np.linalg.norm(P2[:,k]-pos,axis=1)*1000; an=np.degrees(np.arccos(np.clip((np.einsum("nij,nij->n",R_[:,k].detach().numpy(),Ro)-1)/2,-1,1))); print(nm,"hand off mm",d.max().round(1),"turned off deg",an.max().round(),"sword: pommel",SW[L,:3,3].round(2),"tip",(SW[L]@[1.047,0,0,1])[:3].round(2),"lowest",(SW@np.array([1.047,0,0,1]))[:,2].min().round(2),"hand",pos[L].round(2)); z.update(th=t,G=G2.astype(np.float32),P=P2.astype(np.float32),sword=SW.astype(np.float32),hold=hold); np.savez(f"act_{nm}.npz",**z)
