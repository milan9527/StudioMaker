"""rigb.py : the skeleton in the bind stand and what every thing he wears hangs on -> rig.npz"""
import sys,numpy as np,trimesh; from scipy.spatial import cKDTree; from scipy.sparse import coo_matrix
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); Z3="../zb/d/"; b=np.load("body.npz",allow_pickle=True); rl=np.load("relsk.npz"); JN=[str(x) for x in b["JN"]]; I=JN.index; par=b["par"]; A=np.array([[1.,0,0],[0,0,-1],[0,1,0]])          # MHR -> ours
def q2m(q): x,y,z,w=q.T; return np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],-1).reshape(-1,3,3)
RJ=A@q2m(b["sk"][:,3:7].astype(float)); PJ=(b["sk"][:,:3]/100+b["tr"]).astype(float)@A.T; hd=np.load(Z3+"hands.npz"); P0=np.load("../mhr/poses.npz"); jr=P0["jr"].astype(float); Rr=q2m(rl["sk"][:,3:7].astype(float)); FL=np.diag([-1.,1,1])
fk=lambda s:[n for n in JN if n.startswith(s) and any(t in n for t in("wrist","thumb","index","middle","ring","pinky")) and n!=s+"wrist_twist"]
for s,S in(("l_","L"),("r_","R")):          # the hands as they were built
    Rm,o=hd[S+"_Rm"],hd[S+"_o"]
    for n in fk(s):
        k=I("l_"+n[2:]); PJ[I(n)]=(jr[k]-jr[I("l_wrist")])@Rm.T+o; R=Rm@Rr[k]; 
        if s=="r_":          # the mirror of a joint: MHR turns the axes of the right side by its own rule
            C=(A@q2m(np.array([[0,0,0,1.]]))[0]); R=Rm@Rr[k]@FL
        RJ[I(n)]=R
# what MHR itself does with left and right: for the bind of the body, axes of the right = mirrored left times D
d0=np.load("rest.npz"); G0=q2m(d0["q"]); D=np.array([FL@G0[I("l_"+n[2:])].T.T for n in fk("r_")]); DD={n:(FL@G0[I("l_"+n[2:])]).T@G0[I(n)] for n in fk("r_")}; print("rule of the mirror",np.unique(np.array([m.round(2).ravel() for m in DD.values()]),axis=0).reshape(-1,3,3).tolist())
for n in fk("r_"): RJ[I(n)]=hd["R_Rm"]@Rr[I("l_"+n[2:])]@DD[n]
print("handed",np.linalg.det(RJ).min().round(3),np.linalg.det(RJ).max().round(3)); w2=[np.degrees(np.arccos(np.clip((np.trace((RJ[I(s+"wrist_twist")].T@RJ[I(s+"wrist")])@((A@q2m(b['sk'][:,3:7].astype(float)))[I(s+"wrist_twist")].T@(A@q2m(b['sk'][:,3:7].astype(float)))[I(s+"wrist")]).T)-1)/2,-1,1))).round() for s in("l_","r_")]; print("hand against the forearm of the body, degrees",w2)
# bones kept: helpers of the twist go to their owner (the lower half of the forearm turns with the hand)
own={}
for i,n in enumerate(JN):
    o=n
    if n.endswith("_proc"): o=JN[par[i]]; o=n[:2]+"wrist_twist" if "lowarm_twist3" in n or "lowarm_twist4" in n else o
    elif n.startswith(("c_teeth","c_tongue","c_jaw","c_head_null")) or "_eye" in n: o="c_head"
    elif n.endswith("_null"): o=JN[par[i]]
    elif n.endswith(("talocrural","subtalar","transversetarsal")): o=n[:2]+"foot"
    elif n=="body_world": o="root"
    own[n]=o
keep=[n for n in JN if own[n]==n]; K={n:i for i,n in enumerate(keep)}; kp=[]
for n in keep:
    p=par[I(n)]
    while p>=0 and own[JN[p]]!=JN[p]: p=par[p]
    kp.append(keep.index(own[JN[p]]) if p>=0 and own[JN[p]]!=n else -1)
print("bones",len(keep),keep); m=np.array([K[own[n]] for n in JN]); nb=len(keep)
dense=lambda si,sw:np.asarray(coo_matrix((sw.ravel(),(np.repeat(np.arange(len(si)),si.shape[1]),m[si.ravel()])),(len(si),nb)).todense())
BW=dense(b["si"],b["sw"].astype(float)); BW/=BW.sum(1,keepdims=True); BV=b["v"].astype(float)@A.T
# under the armour nothing stands out farther than the body the armour was measured on
st=np.load(Z3+"stand.npz"); MB,MF=st["B"].astype(float),st["bf"]; e_=np.cross(MB[MF[:,2]]-MB[MF[:,0]],MB[MF[:,3]]-MB[MF[:,1]]); MN=np.stack([np.bincount(MF.ravel(),np.repeat(e_[:,c_],4),len(MB)) for c_ in range(3)],1); MN/=np.linalg.norm(MN,axis=1,keepdims=True)+1e-12; MN*=np.sign((MN*(MB-MB.mean(0)))[np.abs(MB[:,2]-1.2)<.1].sum()); zn=BW[:,[K[n] for n in keep if any(t in n for t in("spine","root","upleg","lowleg","uparm","lowarm"))]].sum(1)>.6; i_=np.flatnonzero(zn&(BV[:,2]>.12)); d_,j_=cKDTree(MB).query(BV[i_],k=6); gp=np.median(((BV[i_][:,None]-MB[j_])*MN[j_]).sum(-1),1); mv_=np.zeros((len(BV),3)); mv_[i_]=-MN[j_[:,0]]*np.clip(gp+.001,0,.04)[:,None]; F_=b["f"]; e2=np.concatenate([F_[:,[0,1]],F_[:,[1,2]],F_[:,[2,0]]]); M_=coo_matrix((np.ones(2*len(e2)),(np.r_[e2[:,0],e2[:,1]],np.r_[e2[:,1],e2[:,0]])),(len(BV),)*2).tocsr(); g2=np.maximum(np.asarray(M_.sum(1)).ravel(),1)[:,None]
for _ in range(12): mv_=.5*mv_+.5*(M_@mv_)/g2
BV=BV+mv_; print("body drawn in, mm",(np.linalg.norm(mv_,axis=1)*1000).max().round(1)); kd=cKDTree(BV); hz=PJ[I("l_upleg")][2]; O={}
def near(V,k=12):
    d,i=kd.query(V,k=k); w=1/(d+.004)**2; w/=w.sum(1,keepdims=True); return (BW[i]*w[...,None]).sum(1)
def graph(n,F,it,W):
    e=np.concatenate([F[:,[a,(a+1)%F.shape[1]]] for a in range(F.shape[1])]); M=coo_matrix((np.ones(2*len(e)),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),(n,n)).tocsr(); M.data[:]=1; g=np.maximum(np.asarray(M.sum(1)).ravel(),1)[:,None]
    for _ in range(it): W=.4*W+.6*(M@W)/g
    return W
hang=[K[n] for n in("l_upleg","r_upleg")]; rt=K["root"]
def skirt(V):          # what hangs from the belt: the hips above, more and more the thighs below
    t=S_((hz+.03-V[:,2])/.42)*.80; l=S_((V[:,0]+.13)/.26); W=np.zeros((len(V),nb)); W[:,hang[0]]=t*l; W[:,hang[1]]=t*(1-l); W[:,rt]=1-t; return W
arm_b=[K[n] for n in keep if n[:2] in("l_","r_") and any(t in n for t in("arm","wrist","thumb","index","middle","ring","pinky"))]; leg_b=[K[n] for n in keep if any(t in n for t in("upleg","lowleg","foot","ball"))]
def trunk(V):          # a stiff shell: no arms, no legs
    W=near(V,60); W[:,arm_b]=0; cv_=[K['l_clavicle'],K['r_clavicle']]; W[:,K['c_spine3']]+=W[:,cv_].sum(1); W[:,cv_]=0; W[:,rt]+=W[:,leg_b].sum(1); W[:,leg_b]=0; return W/np.maximum(W.sum(1,keepdims=True),1e-9)
def piece(V,p,f):          # one piece, one movement
    u,i=np.unique(p,return_inverse=True); c=np.stack([np.bincount(i,V[:,k])/np.bincount(i) for k in range(3)],1); return f(c)[i]
sh={s:PJ[I(s+"uparm")] for s in("l_","r_")}
def plates(C,fore=True):          # skirt below the belt, shoulder guards with the upper arm, the rest with the trunk
    W=trunk(C); k=C[:,2]<1.03; W[k]=skirt(C[k])
    for s,g in(("l_",1),("r_",-1)):
        q=(C[:,2]>1.30)&(C[:,0]*g>np.interp(C[:,2],[1.44,1.50],[.200,.135])); t=S_((C[:,0]*g-.11)/.14)*.46; U=np.zeros((len(C),nb)); U[:,K[s+"uparm"]]=t; U[:,K[s+"clavicle"]]=(1-t)*.75; U[:,K["c_spine3"]]=(1-t)*.25; W[q]=U[q]
        fo=(C[:,2]<1.20)&(C[:,2]>.90)&(C[:,0]*g>.235)&(np.linalg.norm(np.cross(C-PJ[I(s+"lowarm")],(PJ[I(s+"wrist")]-PJ[I(s+"lowarm")])/np.linalg.norm(PJ[I(s+"wrist")]-PJ[I(s+"lowarm")])),axis=1)<.066)&fore; t=S_(((C-PJ[I(s+"lowarm")])@(PJ[I(s+"wrist")]-PJ[I(s+"lowarm")])/np.sum((PJ[I(s+"wrist")]-PJ[I(s+"lowarm")])**2)-.25)/.6)*.8; U=np.zeros((len(C),nb)); U[:,K[s+"wrist_twist"]]=t; U[:,K[s+"lowarm"]]=1-t; W[fo]=U[fo]
    return W
ar=np.load(Z3+"arm.npz"); cu=np.load(Z3+"cut.npz"); cl=np.load(Z3+"cloth.npz"); bo=np.load(Z3+"boots.npz")
from scipy.sparse.csgraph import connected_components
def comp(n,F): e=np.concatenate([F[:,[a,(a+1)%F.shape[1]]] for a in range(F.shape[1])]); return connected_components(coo_matrix((np.ones(len(e)),(e[:,0],e[:,1])),(n,n)),directed=False)[1]
CP={k:comp(len(ar[k+"_v"]),ar[k+"_f"]) for k in("iron","rivet","brass")}; print("pieces",{k:v.max()+1 for k,v in CP.items()}); O["iron"]=piece(ar["iron_v"].astype(float),CP["iron"],lambda C:plates(C,False)); pv=ar["iron_v"].astype(float); pk=cKDTree(pv[::4])
def asplates(V,k=6): d,i=pk.query(V,k=k); w=1/(d+.002)**2; w/=w.sum(1,keepdims=True); return (O["iron"][::4][i]*w[...,None]).sum(1)
O["rivet"]=piece(ar["rivet_v"].astype(float),CP["rivet"],asplates); O["brass"]=piece(ar["brass_v"].astype(float),CP["brass"],plates); CV=ar["cord_v"].astype(float); W=asplates(CV,16); q=plates(CV); fo=q[:,[K[s_+n] for s_ in("l_","r_") for n in("lowarm","wrist_twist")]].sum(1)>.5; W[fo]=q[fo]; O["cord"]=graph(len(CV),ar["cord_f"],6,W); O["leather"]=graph(len(ar["leather_v"]),ar["leather_f"],14,plates(ar["leather_v"].astype(float)))
bv=cl["b_v"].astype(float); am=S_((cu["b_arm"]-.2)/.5)[:,None]; W=near(bv,16); W[:,leg_b]=0; W/=W.sum(1,keepdims=True); O["bodice"]=graph(len(bv),cl["b_f"],60,W*am+(trunk(bv)*.5+W*.5)*(1-am)); O["skirt"]=skirt(cl["s_v"].astype(float))
for k in("collarL","collarR","whiteL","whiteR"): V=cl[k+"_v"].astype(float); W=trunk(V); W[:,K["c_head"]]=0; W[:,K["c_neck"]]*=.35; O[k]=graph(len(V),cl[k+"_f"],20,W/W.sum(1,keepdims=True))
ft=[K[n] for s in("l_","r_") for n in(s+"lowleg",s+"foot",s+"ball")]
def boot(V,s): W=near(V,20); W=W*np.isin(np.arange(nb),[K[s+n] for n in("lowleg","foot","ball")]); return W/np.maximum(W.sum(1,keepdims=True),1e-9)
for S,s in(("L","l_"),("R","r_")): O["boot"+S]=graph(len(bo[S+"_v"]),bo[S+"_t"],25,boot(bo[S+"_v"].astype(float),s)); O["sole"+S]=boot(bo[S+"_sv"].astype(float),s)
O["trousers"]=near(bo["T_v"].astype(float),20)
# hands: the weights of the scanned model, made fine with the skin
nb_=dense(b["si"],b["sw"].astype(float))[P0["u"]]; nz=np.flatnonzero(nb_.sum(0)>1e-6); L=nb_[:,nz]; out=[]
for a in range(0,len(nz),3): q=L[:,a:a+3]; q=np.c_[q,np.zeros((len(q),3-q.shape[1]))]; out.append(trimesh.remesh.subdivide_loop(q,P0["f"],iterations=3)[0])
W=np.clip(np.concatenate(out,1)[:,:len(nz)],0,None)
for S,s in(("L","l_"),("R","r_")):
    U=np.zeros((len(W),nb))
    for a,c in enumerate(nz): U[:,K[s+keep[c][2:]] if keep[c][:2]=="l_" else c]+=W[:,a]
    U/=U.sum(1,keepdims=True); O["hand"+S]=U
O["body"]=BW; out=dict(**{'cp_'+k:v.astype(np.int32) for k,v in CP.items()},keep=keep,par=np.array(kp),R=np.array([RJ[I(n)] for n in keep]),P=np.array([PJ[I(n)] for n in keep]),BV=BV.astype(np.float32),BF=b["f"],tip=np.array([PJ[[I(c) for c in JN if par[I(c)]==I(n) and (c.endswith("_null") or c in K)]].mean(0) if any(par[I(c)]==I(n) and (c.endswith("_null") or c in K) for c in JN) else PJ[I(n)]+[0,0,.03] for n in keep]))
for k,W in O.items(): i=np.argsort(-W,1)[:,:5]; w=np.take_along_axis(W,i,1); w/=w.sum(1,keepdims=True); out["w_"+k]=w.astype(np.float32); out["i_"+k]=i.astype(np.int16); print(k,len(W),"lost",(1-np.take_along_axis(W,i,1).sum(1)).max().round(3),end=" | ")
np.savez("rig.npz",**out); print("\nRIG")
