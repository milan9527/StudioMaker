"""follow.py CLIP TAKE FROM TO OUT : recorded motion laid on him (feet, knees, hips, trunk, arms, hands; inside the limits of the joints) -> OUT.npz th (frames,204)"""
from move import *; sys.path.insert(0,"."); import rig as RG; from scipy.ndimage import gaussian_filter1d as gf1; import time
def follow(f,k,a,b,fps=24,yaw=0.,smooth=1.,arms=1.):
    T0=time.time(); X,Rw,con=RG.Rig.soma(None,f,k); N=int(round((b-a)*fps)); t=np.clip((a+np.arange(N)/fps)*30,0,len(X)-1.001); i=t.astype(int); u=(t-i)[:,None]; X=X[i]*(1-u[...,None])+X[i+1]*u[...,None]; Rw=RG.slerp(Rw[i],Rw[i+1],np.broadcast_to(u,Rw[i].shape[:2])); X=gf1(X,smooth,axis=0); KI=RG.KI
    f0=Rw[:,KI("Hips")]@np.array([0,-1.,0]); h0=math.atan2(f0[:,0].mean(),-f0[:,1].mean()); Q=RG.rz(np.radians(yaw)-h0); X=(X-X[0,KI("Hips")]*[1,1,0])@Q.T; Rw=Q@Rw
    d=lambda p,q:np.linalg.norm(X[0,KI(p)]-X[0,KI(q)]); P0=PB.numpy(); D=lambda p,q:np.linalg.norm(P0[K[p]]-P0[K[q]]); g=(D("l_upleg","l_lowleg")+D("l_lowleg","l_foot"))/(d("LeftLeg","LeftShin")+d("LeftShin","LeftFoot")); X=X*g; ga=(D("l_uparm","l_lowarm")+D("l_lowarm","l_wrist"))/((d("LeftArm","LeftForeArm")+d("LeftForeArm","LeftHand"))*g); low=min(np.percentile(X[:,KI("LeftFoot"),2],3),np.percentile(X[:,KI("RightFoot"),2],3)); X[...,2]+=P0[K["l_foot"],2]-low; print("size",g.round(3),"arms",ga.round(3),"frames",N)
    # where each bone should be; arms from our own shoulders, by direction
    tg={}; 
    for s,S in(("l_","Left"),("r_","Right")): tg[s+"foot"]=(X[:,KI(S+"Foot")],4.); tg[s+"ball"]=(X[:,KI(S+"ToeBase")]+[0,0,P0[K[s+"ball"],2]-np.percentile(X[:,KI(S+"ToeBase"),2],5)],3.); tg[s+"lowleg"]=(X[:,KI(S+"Shin")],1.)
    tg["root"]=(None,0); hipm=(X[:,KI("LeftLeg")]+X[:,KI("RightLeg")])/2; hb=(P0[K["l_upleg"]]+P0[K["r_upleg"]])/2
    ax=dict(c_spine0="Hips",c_spine3="Chest",c_head="Head"); base={n:None for n in ax}; x0=BIND.repeat(N,1); fr=torch.tensor([i for i in FREE if not any(t in PN[i] for t in("thumb","index","middle","ring","pinky"))]); x=x0[:,fr].clone(); ty=PN.index("root_tx"); shift=T_(hipm-hb)@AX; 
    for c in range(3): x[:,(fr==ty+c).nonzero()[0,0]]+=shift[:,c]*10 if 0 else shift[:,c]*ROOTK
    x.requires_grad_(True); op=torch.optim.Adam([x],lr=.03); J={n:T_(v[0]) for n,v in tg.items() if v[0] is not None}; HM_=T_(hipm); rel=lambda n,S:T_(np.einsum("ij,njk->nik",np.eye(3),Rw[:,KI(S)]))@(torch.eye(3)); RW=T_(Rw); nb=dict(l_uparm=("LeftArm","LeftForeArm","l_lowarm"),l_lowarm=("LeftForeArm","LeftHand","l_wrist"),r_uparm=("RightArm","RightForeArm","r_lowarm"),r_lowarm=("RightForeArm","RightHand","r_wrist")); dr={n:T_(RG.un(X[:,KI(b_)]-X[:,KI(a_)])) for n,(a_,b_,_) in nb.items()}
    reg=T_([(.05 if any(t in PN[i] for t in("upleg","knee","uparm","elbow","root")) else .30 if "clavicle" in PN[i] else .12) for i in fr]); Bb=RB
    for it in range(230):
        if it==150: op.param_groups[0]["lr"]=.01
        th=x0.index_put((torch.arange(N)[:,None].expand(-1,len(fr)),fr[None].expand(N,-1)),x); R_,P=fk(th); loss=0
        for n,(v,w) in tg.items():
            if v is not None: loss=loss+((P[:,K[n]]-J[n])**2).sum(1).mean()*w*400
        loss=loss+(((P[:,K["l_upleg"]]+P[:,K["r_upleg"]])/2-HM_)**2).sum(1).mean()*800
        for n,S in ax.items(): loss=loss+((R_[:,K[n]]-RW[:,KI(S)]@Bb[K[n]])**2).sum((1,2)).mean()*(1.2 if n!="c_head" else .8)
        for n,(_,_,c) in nb.items(): q=P[:,K[c]]-P[:,K[n]]; loss=loss+(1-(q/q.norm(dim=1,keepdim=True)*dr[n]).sum(1)).mean()*6*arms
        loss=loss+(reg*(x-BIND[fr])**2)[:, [i for i,q_ in enumerate(fr) if "root" not in PN[q_]]].sum(1).mean()*.5+20*(torch.relu(LO-th)**2+torch.relu(th-HI)**2).sum(1).mean()+((x[2:]-2*x[1:-1]+x[:-2])**2).sum(1).mean()*60
        op.zero_grad(); loss.backward(); op.step()
        if it%75==0 or it==229: print(it,round(loss.item(),3),"feet mm",(1000*(P[:,K["l_foot"]]-J["l_foot"]).norm(dim=1)).mean().item().__round__(1),"hips",round((1000*((P[:,K["l_upleg"]]+P[:,K["r_upleg"]])/2-HM_).norm(dim=1)).mean().item(),1),round(time.time()-T0),"s",flush=True)
    return th.detach().numpy()
with torch.no_grad(): a_=BIND.clone(); a_[PN.index("root_tx")]+=1.; ROOTK=1/float((fk(a_[None])[1][0,0]-PB[0]).norm())
if __name__=="__main__": f,k,a,b,o=sys.argv[1:6]; print("one step of root",ROOTK); np.savez(o,th=follow(f,int(k),float(a),float(b)))
