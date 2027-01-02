"""perform.py : 时揖 (史记·绛侯世家: a man in armour does not kneel, he bows with joined hands; 周礼·司仪: the hands pushed out level) and then pointing, solved as one movement -> two.npz
  left hand round the right fist, arms round, hips go back, back and head one line, 30 degrees; timing of the bow from recorded bows (CMU 111_02)"""
from move import *; sys.path.insert(0,"."); import rig as RG; from scipy.ndimage import gaussian_filter1d as gf1
N=204; t=np.arange(N); S5=lambda x:np.clip(x,0,1)**3*(np.clip(x,0,1)*(6*np.clip(x,0,1)-15)+10); BW=lambda x:np.interp(x,np.linspace(0,1,7),[0,.10,.34,.62,.84,.965,1.]); E=lambda a,b:S5((t-a)/(b-a)); P0=PB.numpy(); R0=RB.numpy()
clasp=E(10,36)*(1-E(124,150)); bow=BW(np.clip((t-44)/30.,0,1))*(1-BW(np.clip((t-90)/32.,0,1))); bow=gf1(bow,1.6); point=E(160,184); ANG=np.radians(float(os.environ.get("ANG","31"))) if "os" in globals() else np.radians(31.)
rx=lambda a:np.stack([np.stack([0*a+1,0*a,0*a],-1),np.stack([0*a,np.cos(a),-np.sin(a)],-1),np.stack([0*a,np.sin(a),np.cos(a)],-1)],-2)          # forward = towards -y for a>0
fwd=lambda a:rx(a)          # turns up (0,0,1) into (0,-sin,cos)
GAP=float(sys.argv[1]) if len(sys.argv)>1 else 0.
def frame(al,pl,right):          # axes of a hand from the way of the fingers and of the palm
    x=RG.un(np.asarray(al,float)); p=np.asarray(pl,float); p=RG.un(p-x*(p*x).sum(-1,keepdims=True)); z=np.cross(x,p); return np.stack([x,p,z],-1) if not right else np.stack([-x,-p,-z],-1)*1.
Rl0,Rr0=R0[K["l_wrist"]],R0[K["r_wrist"]]; chk=lambda R_,r:np.round(np.linalg.det(R_),2)
# the joined hands as one thing, after photographs of the rite: open hands, fingers together; the left palm lies on the back of the right hand, crossed; palms to himself, thumbs up
CJ=json.load(open("clasp.json")) if os.path.exists("clasp.json") else {}; TK=CJ.get("TK",.044)+.0015; c=np.stack([0*t,-.475-.235*bow,1.372-.055*bow],1); tilt=fwd(.30*ANG*bow); dl=RG.un(np.array([-.93,-.16,.33])); dr_=RG.un(np.array([.93,-.16,.33])); pal=.079
loc=dict(l_p=-dl*pal+np.array([0,-TK,0]),r_p=-dr_*pal+np.array([0,0,0])); Lc=frame(dl,(.05,1,.0),False); Rc=frame(dr_,(-.05,1,.0),True)
if np.linalg.det(Rc)*np.linalg.det(Rr0)<0: Rc[:,2]*=-1
if np.linalg.det(Lc)*np.linalg.det(Rl0)<0: Lc[:,2]*=-1
pl=c+np.einsum("nij,j->ni",tilt,loc["l_p"]); pr=c+np.einsum("nij,j->ni",tilt,loc["r_p"]); OL,OR_=tilt@Lc,tilt@Rc
way=lambda a,b,w,bulge:a*(1-w[:,None])+b*w[:,None]+np.asarray(bulge)*(4*w*(1-w))[:,None]; lp=way(P0[K["l_wrist"]],pl,clasp,(.05,-.05,0)); rp=way(P0[K["r_wrist"]],pr,clasp,(-.05,-.05,0)); sl=lambda A,B,w:RG.slerp(np.broadcast_to(A,B.shape),B,w); OL=sl(Rl0,OL,clasp); OR_=sl(Rr0,OR_,clasp)
ptp=np.array([-.235,-.56,1.395]); Rp=frame((-.10,-1,.05),(.30,.0,-1),True); Rp[:,2]*=np.sign(np.linalg.det(Rp)*np.linalg.det(Rr0)); rp=way(rp,np.broadcast_to(ptp,rp.shape),point,(-.06,-.02,0)); OR_=sl(OR_,np.broadcast_to(Rp,OR_.shape).copy(),point) if 0 else np.stack([RG.slerp(OR_[i],Rp,np.array(point[i])) for i in range(N)])
# trunk: the hips turn and go back, the back stays straight, the head stays in the line of the back
a=bow*ANG; br=.006*np.sin(t/24*2*np.pi/4.2); root=fwd(.60*a)@R0[K["root"]]; sp3=fwd(a+br)@R0[K["c_spine3"]]; yawp=RG.rz(-.16*point); sp3=yawp@sp3; head=RG.rz(-.10*point)@fwd(a*1.10+.03*point)@R0[K["c_head"]]; hb=(P0[K["l_upleg"]]+P0[K["r_upleg"]])/2; hips=hb+np.stack([0*t,.095*bow,-.012*bow],1)
# elbows: round and a little lower than the hands
el=np.stack([.350*np.ones(N),-.235-.170*bow,1.235-.020*bow],1); er=el*[-1,1,1]; wel=clasp*(1-point)
OP=dict(index1_rz=.10,index2_rz=.13,index3_rz=.07,middle1_rz=.12,middle2_rz=.14,middle3_rz=.07,ring1_rz=.13,ring2_rz=.14,ring3_rz=.07,pinky1_rz=.14,pinky2_rz=.13,pinky3_rz=.06,index1_ry=-.135,ring1_ry=.13,pinky1_ry=.255,**json.loads(os.environ.get("TH",'{"thumb0_rz":-0.18,"thumb0_ry":-0.34,"thumb1_rz":-0.2,"thumb2_rz":0.05,"thumb3_rz":0.05}'))); WR=dict(OP,**{k:v for k,v in CJ.items() if k!='TK'}); FS=dict(OP,**{f+j:v for f in('index','middle','ring','pinky') for j,v in(('1_rz',.20),('2_rz',.20),('3_rz',.10))})
base=BIND.numpy(); x0=np.tile(base,(N,1))
for n_,v in WR.items(): i=PN.index("l_"+n_); x0[:,i]=base[i]+(v-base[i])*E(16,38)*(1-E(122,146))
for n_,v in FS.items(): i=PN.index("r_"+n_); x0[:,i]=base[i]+(v-base[i])*E(14,32)*(1-E(126,150))+(HAND["point"].get(n_,0)-base[i])*E(162,182)
x0=T_(x0); fr=torch.tensor([i for i in FREE if not any(q in PN[i] for q in("thumb","index","middle","ring","pinky"))]); idx=(torch.arange(N)[:,None].expand(-1,len(fr)),fr[None].expand(N,-1)); x=x0[:,fr].clone().requires_grad_(True); op=torch.optim.Adam([x],lr=.03); reg=T_([(.015 if any(q in PN[i] for q in("uparm","elbow","lowarm","knee","upleg","wrist")) else 0. if "root" in PN[i] else .10 if "clavicle" in PN[i] else .03) for i in fr]); TT={k:T_(v) for k,v in dict(lp=lp,rp=rp,OL=OL,OR=OR_,root=root,sp3=sp3,head=head,hips=hips,el=el,er=er,wel=wel,cl=clasp).items()}; feet={b:T_(P0[K[b]]) for b in("l_foot","r_foot","l_ball","r_ball")}
IT=int(os.environ.get("IT","420")) if "os" in globals() else 420
SH={}
for s_,sg,act in(("l_",1,clasp),("r_",-1,np.maximum(clasp,point))):
    r0=(R0[K["c_spine3"]].T@(P0[K[s_+"uparm"]]-P0[K["c_spine3"]])); up=.004*act+.006*(bow if s_=="l_" else np.maximum(bow,point)); fo=.010*act+.014*(bow if s_=="l_" else np.maximum(bow,point)); w_=np.stack([0*t,-fo,up],1); SH[s_]=T_(r0+w_@R0[K["c_spine3"]])
def shoulders(Rw,P): return sum((((torch.einsum("nij,ni->nj",Rw[:,K["c_spine3"]],P[:,K[s_+"uparm"]]-P[:,K["c_spine3"]])-q)**2).sum(1)).mean() for s_,q in SH.items())
mid=T_(4*clasp*(1-clasp)+4*point*(1-point))          # on the way the hands may turn as they like
for k in range(IT):
    if k==int(IT*.7): op.param_groups[0]["lr"]=.008
    th=x0.index_put(idx,x); Rw,P=fk(th); at=lambda n,q,w:(((P[:,K[n]]-q)**2).sum(1)*w).mean(); ax=lambda n,q,w:(((Rw[:,K[n]]-q)**2).sum((1,2))*w).mean(); one=1.+9*TT["cl"]
    L=sum(at(n,q,3000.) for n,q in feet.items())+at("l_wrist",TT["lp"],900.*one)+at("r_wrist",TT["rp"],900.*one)+ax("l_wrist",TT["OL"],2.*one*(1-.85*mid))+ax("r_wrist",TT["OR"],2.*one*(1-.85*mid))+ax("root",TT["root"],50.)+ax("c_spine3",TT["sp3"],220.)+ax("c_head",TT["head"],40.)+(((P[:,K["l_upleg"]]+P[:,K["r_upleg"]])/2-TT["hips"])**2).sum(1).mean()*900+12000*shoulders(Rw,P)+((P[:,K['c_spine3'],0]-float(P0[K['c_spine3'],0]))**2).mean()*6000+((P[:,K['c_head'],0]-float(P0[K['c_head'],0]))**2).mean()*4000+((P[:,0,0]-float(P0[0,0]))**2).mean()*6000+at("l_lowarm",TT["el"],70.*TT["wel"])+at("r_lowarm",TT["er"],70.*TT["wel"])+(reg*(x-BIND[fr])**2).sum(1).mean()+20*(torch.relu(LO-th)**2+torch.relu(th-HI)**2).sum(1).mean()+((x[2:]-2*x[1:-1]+x[:-2])**2).sum(1).mean()*40
    op.zero_grad(); L.backward(); op.step()
e=lambda n,q:round(float((P[:,K[n]]-q).norm(dim=1).max()*1000),1); print("loss",round(L.item(),3),"mm at most: wrists",e("l_wrist",TT["lp"]),e("r_wrist",TT["rp"]),"feet",[e(n,q) for n,q in feet.items()]); np.savez("two.npz",th=th.detach().numpy())
G,_,Pn=mats(th.detach()); up=lambda n:np.degrees(np.arctan2(-G[:,K[n]][:,1,2],G[:,K[n]][:,2,2])).round(); i=[0,40,60,80,100,124,152,190]; print("frame",i); [print(" ",n,"forward",up(n)[i]) for n in("root","c_spine3","c_head")]
# do the hands touch, and not go through each other?
from scipy.spatial import cKDTree; hd=np.load("/home/ec2-user/lab/zb/d/hands.npz")
for f in(44,80,110):
    A,B=[skin("hand"+s,hd[s+"_v"].astype(float),G[f]) for s in "LR"]; F=hd["f"]; e_=np.cross(B[F[:,1]]-B[F[:,0]],B[F[:,2]]-B[F[:,0]]); Nn=np.stack([np.bincount(F.ravel(),np.repeat(e_[:,c_],3),len(B)) for c_ in range(3)],1); Nn/=np.linalg.norm(Nn,axis=1,keepdims=True)+1e-12; Nn*=np.sign(Nn[B[:,0].argmax(),0]); d,j=cKDTree(B).query(A[::5]); s_=((A[::5]-B[j])*Nn[j]).sum(1)*1000; q=d<.03; print("hands at",f,"deepest mm",s_[q].min().round(1),"1 %",np.percentile(s_[q],1).round(1),"share within 3 mm",(np.abs(s_[q])<3).mean().round(2))
