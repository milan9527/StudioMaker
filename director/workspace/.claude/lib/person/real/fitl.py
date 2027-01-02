"""fitl.py : MHR laid into the cast of Lincoln's left hand -> linc/fit.npz (form and joints of the fitted hand, pose)"""
import sys,json,time; sys.path.insert(0,"/home/ec2-user/lab/mhr"); from mh import *; from scipy.spatial import cKDTree
T0=time.time(); un=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12); I=JN.index; z=np.load("linc/b.npz"); S,SF=z["V"].astype(float)/1000,z["F"]
def nr(V,F): e=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); return un(np.stack([np.bincount(F.ravel(),np.repeat(e[:,c],3),len(V)) for c in range(3)],1))
SN=nr(S,SF); q=json.load(open("linc/lm.json")); kd=cKDTree(S); P={k:np.array(v)/1000 for k,v in q.items()}; inn=lambda k,d:P[k]-SN[kd.query(P[k],k=60)[1]].mean(0)*d
tg={"l_index1":inn("k1",.011),"l_middle1":inn("k2",.011),"l_ring1":inn("k3",.011),"l_pinky1":inn("k4",.010),"l_index2":inn("pip1",.010),"l_middle2":inn("pip2",.010),"l_ring2":inn("pip3",.010),"l_pinky2":inn("pip4",.009),"l_wrist":inn("wr",.020),"l_thumb_null":inn("tip",.007),"l_thumb3":inn("tip_ip",.010),"l_thumb2":inn("tip_mcp",.012)}
ja=[I(k) for k in tg]; jt=torch.tensor(np.array(list(tg.values())),dtype=torch.float32); _,wh=part("l"); hv=np.flatnonzero(wh>.3); mp=np.full(len(wh),-1); mp[hv]=np.arange(len(hv)); hf=mp[F[(wh>.3)[F].all(1)]]; print("hand points",len(hv))
names=[n for n in PN if n.startswith("l_") and any(t in n for t in("thumb","index","middle","ring","pinky"))]; ix=torch.tensor([PN.index(n) for n in names]); th=torch.zeros(len(names),requires_grad=True); idt=torch.zeros(45,requires_grad=True); ls=torch.tensor([.0],requires_grad=True); lim=None
v,j=run(); A=np.array([j[a] for a in ja]); B=jt.numpy(); ca,cb=A[:9].mean(0),B[:9].mean(0); U,_,Vt=np.linalg.svd((A[:9]-ca).T@(B[:9]-cb)); D=np.diag([1,1,np.sign(np.linalg.det(Vt.T@U.T))]); R0=torch.tensor(Vt.T@D@U.T,dtype=torch.float32); ca,cb=[torch.tensor(x,dtype=torch.float32) for x in(ca,cb)]; r=torch.zeros(3,requires_grad=True); t=torch.zeros(3,requires_grad=True)
def rot(w): K=torch.stack([torch.stack([0*w[0],-w[2],w[1]]),torch.stack([w[2],0*w[0],-w[0]]),torch.stack([-w[1],w[0],0*w[0]])]); return torch.linalg.matrix_exp(K)
def fwd():
    p=torch.zeros(1,204).index_put((torch.zeros(len(ix),dtype=torch.long),ix),th); v,s=M(idt[None],p,None,apply_correctives=True); R=rot(r)@R0; k=torch.exp(ls); f=lambda x:(x/100-ca)@R.T*k+cb+t; return f(v[0]),f(s[0,:,:3])
bend=torch.tensor([1. if n.endswith("rz") else 0. for n in names]); op=torch.optim.Adam([dict(params=[th],lr=.03),dict(params=[idt],lr=.03),dict(params=[ls],lr=.004),dict(params=[r],lr=.02),dict(params=[t],lr=.001)])
# where the cast is a hand: the back, from the wrist to the bent joints, and the outside of the thumb
W=P["wr"]; ok=(S[:,1]<W[1]+.004)&(SN[:,2]<.25); ok|=(S[:,0]>-.062)&(S[:,1]<.02)&(SN@np.array([.8,0,-.3])>.1); si=np.flatnonzero(ok); rg=np.random.default_rng(0); si=rg.choice(si,9000,replace=False); print("samples",len(si),"of",ok.sum())
for it in range(420):
    if it==160:
        for g_ in op.param_groups: g_["lr"]*=.4
    v,j=fwd(); Lj=((j[ja]-jt)**2).sum(1); wl=1. if it<140 else .03; loss=wl*Lj.mean()*1e4+.02*((th*(1-bend))**2).sum()*4+.004*(idt**2).sum()+.02*(torch.relu(-.1-th*bend)**2).sum()*20
    if it>=90:
        if (it-90)%6==0:
            X=v.detach().numpy()[hv].astype(float); N=nr(X,hf); c=np.sign((N*(X-X.mean(0))).sum()); N*=c; d,i=cKDTree(np.c_[X,N*.012]).query(np.c_[S[si],SN[si]*.012]); g=((N[i]*SN[si]).sum(1)>.35)&(np.linalg.norm(X[i]-S[si],axis=1)<(.014 if it<180 else .007)); a=torch.tensor(hv[i[g]]); nt=torch.tensor(SN[si][g],dtype=torch.float32); pt=torch.tensor(S[si][g],dtype=torch.float32); gr=g.mean()
        e=(v[a]-pt); dn_=(e*nt).sum(1); loss=loss+(torch.sqrt(dn_**2+.0008**2)-.0008).mean()*3e3*.35+(e**2).sum(1).mean()*1e4*.12
    op.zero_grad(); loss.backward(); op.step()
    if it%60==0 or it==419: print(it,round(loss.item(),3),"joints mm",(Lj.detach().sqrt()*1000).numpy().round(1),"" if it<90 else f"gap mm {1000*dn_.detach().abs().median():.2f} used {gr:.2f}",round(time.time()-T0),"s",flush=True)
v,j=fwd(); v,j=v.detach().numpy(),j.detach().numpy(); print("scale",np.exp(ls.item()).round(3),{n:round(float(a),2) for n,a in zip(names,th.detach())},"identity",idt.detach().numpy().round(1)); np.savez("linc/fit.npz",v=v,j=j,hv=hv,th=th.detach().numpy(),names=names,ident=idt.detach().numpy(),scale=np.exp(ls.item()),SN=SN)
