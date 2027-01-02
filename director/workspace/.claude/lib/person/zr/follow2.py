"""follow2.py CLIP.bvh FROM TO OUT : a walk recorded on a real man (CMU) laid on him. His own upright carriage stays; what the man does with it (sway, turn, steps, arms) comes from the recording"""
from move import *; sys.path[:0]=["."]; import rig as RG; from bvh import read; from scipy.ndimage import gaussian_filter1d as gf1
N2={"Hips":"Hips","LeftLeg":"LeftUpLeg","LeftShin":"LeftLeg","LeftFoot":"LeftFoot","LeftToeBase":"LeftToeBase","Chest":"Spine1","Head":"Head","LeftArm":"LeftArm","LeftForeArm":"LeftForeArm","LeftHand":"LeftHand"}; N2.update({k.replace("Left","Right"):v.replace("Left","Right") for k,v in N2.items() if "Left" in k})
def source(f,a,b,fps=24*float(os.environ.get('SLOW','1.08')),sm=.035):
    nm,par,off,P,R_,f0=read(f); B2=RG.B2; X=P@B2.T*.056444; Rw=B2@R_@B2.T; q=sm*f0; X=gf1(X,q,axis=0,mode="nearest"); W=gf1(Rw,q,axis=0,mode="nearest"); U,_,Vt=np.linalg.svd(W); Rw=U@Vt; t=np.arange(int(round((b-a)*fps)))/fps+a; i=np.clip((t*f0).round().astype(int),0,len(X)-1); J={k:nm.index(v) for k,v in N2.items()}; return {k:X[i,j] for k,j in J.items()},{k:Rw[i,j] for k,j in J.items()}
DROP=float(__import__("os").environ.get("DROP",".014"))
def follow(f,a,b,roll=float(os.environ.get('ROLL','.30')),turn=float(os.environ.get('TURN','.50')),arms=1.,out=.06,it=300):
    X,Rw=source(f,a,b); N=len(X["Hips"]); mid=(X["LeftLeg"]+X["RightLeg"])/2; d=mid[-1]-mid[0]; h0=math.atan2(d[0],-d[1]); Q=RG.rz(-h0); o=mid[0]*[1,1,0]; X={k:(v-o)@Q.T for k,v in X.items()}; Rw={k:Q@v for k,v in Rw.items()}; P0=PB.numpy(); D=lambda p,q:np.linalg.norm(P0[K[p]]-P0[K[q]]); l=lambda p,q:np.median(np.linalg.norm(X[p]-X[q],axis=1)); g=(D("l_upleg","l_lowleg")+D("l_lowleg","l_foot"))/(l("LeftLeg","LeftShin")+l("LeftShin","LeftFoot")); X={k:v*g for k,v in X.items()}
    ST=float(os.environ.get('STRIDE','.80')); tv={S:X[S+'ToeBase']-X[S+'Foot'] for S in('Left','Right')}
    for k_ in('Hips','LeftLeg','RightLeg','LeftShin','RightShin','LeftFoot','RightFoot'): X[k_]=X[k_]*[1,ST,1]
    for S in tv: X[S+'ToeBase']=X[S+'Foot']+tv[S]
    low=np.mean([np.percentile(X[s+"Foot"][:,2],8) for s in("Left","Right")]); dz=P0[K["l_foot"],2]-low; X={k:v+[0,0,dz] for k,v in X.items()}
    # carriage: the mean of his trunk, hips and head is laid on our upright stand; the sideways part of what remains a little calmer
    def about(n):
        R_=Rw[n]; U,_,Vt=np.linalg.svd(R_.mean(0)); M0=U@np.diag([1,1,np.linalg.det(U@Vt)])@Vt; w=RG.log(R_@M0.T); w=w*[.45,roll,turn]; return RG.exp(w)
    ori={"root":about("Hips"),"c_spine3":about("Chest"),"c_head":about("Head")}; fk0=fk; hm=(X["LeftLeg"]+X["RightLeg"])/2; hb=(P0[K["l_upleg"]]+P0[K["r_upleg"]])/2; hm[:,0]=hm[:,0].mean()+(hm[:,0]-hm[:,0].mean())*roll; tt_=np.arange(N); ln=np.polyval(np.polyfit(tt_,hm[:,1],1),tt_); hm[:,1]=ln+(hm[:,1]-ln)*.35; hm[:,2]=hm[:,2].mean()+(hm[:,2]-hm[:,2].mean())*.75; hm[:,2]+=hb[2]-hm[:,2].max()-DROP          # a quiet carriage: what the eye sees of the trunk is calmed, the steps stay
    un=RG.un; dr={}
    for s,S,sg in(("l_","Left",1),("r_","Right",-1)):          # arms hang a little away from the armour
        for n,A_,B_ in((s+"uparm",S+"Arm",S+"ForeArm"),(s+"lowarm",S+"ForeArm",S+"Hand")): v=un(X[B_]-X[A_]); m=v.mean(0); b0=un(P0[K[s+("lowarm" if "uparm" in n else "wrist")]]-P0[K[n]]); v=v+(b0-m)*np.array([1.,.55,.3]); v[:,0]+=sg*out; dr[n]=T_(un(v))
    nxt=dict(l_uparm="l_lowarm",l_lowarm="l_wrist",r_uparm="r_lowarm",r_lowarm="r_wrist"); fr=torch.tensor([i for i in FREE if not any(t in PN[i] for t in("thumb","index","middle","ring","pinky"))]); ty=PN.index("root_tx"); x0=BIND.repeat(N,1); x=x0[:,fr].clone(); sh=T_(hm-hb)@AX
    for c in range(3): x[:,(fr==ty+c).nonzero()[0,0]]+=sh[:,c]*10
    x.requires_grad_(True); op=torch.optim.Adam([x],lr=.03); foot={s+b:T_(X[S+e]) for s,S in(("l_","Left"),("r_","Right")) for b,e in(("foot","Foot"),)}; toe={}
    for s,S in(("l_","Left"),("r_","Right")): v=un(X[S+"ToeBase"]-X[S+"Foot"]); b0=un(P0[K[s+"ball"]]-P0[K[s+"foot"]]); i=X[S+"Foot"][:,2]<np.percentile(X[S+"Foot"][:,2],25); m=un(v[i].mean(0)); q=RG.between(m,un(np.array([m[0],m[1],b0[2]/np.linalg.norm(b0[:2])*np.linalg.norm(m[:2])]))); toe[s+"foot"]=T_(v@q.T)
    HM=T_(hm); OR={n:T_(v) for n,v in ori.items()}; reg=T_([(.03 if any(t in PN[i] for t in("upleg","knee","uparm","elbow","root","foot")) else .30 if "clavicle" in PN[i] else .10) for i in fr]); nr=[i for i,q_ in enumerate(fr) if "root" not in PN[q_]]; idx=(torch.arange(N)[:,None].expand(-1,len(fr)),fr[None].expand(N,-1))
    for k in range(it):
        if k==int(it*.65): op.param_groups[0]["lr"]=.008
        th=x0.index_put(idx,x); R_,P=fk(th); loss=(((P[:,K["l_upleg"]]+P[:,K["r_upleg"]])/2-HM)**2).sum(1).mean()*1600
        for n,v in foot.items(): loss=loss+((P[:,K[n]]-v)**2).sum(1).mean()*3000; q=P[:,K[n[:2]+"ball"]]-P[:,K[n]]; loss=loss+(1-(q/q.norm(dim=1,keepdim=True)*toe[n]).sum(1)).mean()*12
        for n,v in OR.items(): loss=loss+((R_[:,K[n]]-v@RB[K[n]])**2).sum((1,2)).mean()*dict(root=40.,c_spine3=20.,c_head=12.)[n]
        mid_=(P[:,K['l_foot'],0]+P[:,K['r_foot'],0]).mean()/2*0; loss=loss+((P[:,K['c_head'],0]-HM[:,0].mean())**2).mean()*900+((P[:,K['c_spine3'],0]-HM[:,0].mean())**2).mean()*900
        for n,c in nxt.items(): q=P[:,K[c]]-P[:,K[n]]; loss=loss+(1-(q/q.norm(dim=1,keepdim=True)*dr[n]).sum(1)).mean()*8*arms
        loss=loss+(reg*(x-BIND[fr])**2)[:,nr].sum(1).mean()*.4+20*(torch.relu(LO-th)**2+torch.relu(th-HI)**2).sum(1).mean()+((x[2:]-2*x[1:-1]+x[:-2])**2).sum(1).mean()*25; op.zero_grad(); loss.backward(); op.step()
    print(f.split("/")[-1],"size",g.round(3),"frames",N,"loss",round(loss.item(),3),"feet mm",(1000*(P[:,K["l_foot"]]-foot["l_foot"]).norm(dim=1)).mean().item().__round__(1),"hips mm",round((1000*((P[:,K["l_upleg"]]+P[:,K["r_upleg"]])/2-HM).norm(dim=1)).mean().item(),1),flush=True); return th.detach().numpy()
if __name__=="__main__": f,a,b,o=sys.argv[1:5]; np.savez(o,th=follow(f,float(a),float(b)))
