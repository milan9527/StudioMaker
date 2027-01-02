"""pose.py : the man standing easily (bind pose of armour and robe): body, hands' places, our head -> d/stand.npz"""
import sys,numpy as np; W="/home/ec2-user/lab/cb/who/"; z=np.load(W+"zhouz/b/char.npz",allow_pickle=True); o=np.load(W+"zhou/takes/p0_rig.npz"); bones=[str(b) for b in z["bones"]]; I=bones.index; par=z["parents"]; H=z["H"].astype(float); R=o["G"][0][:,:3,:3].astype(float)
def exp(ax,a): ax=np.array(ax,float); ax/=np.linalg.norm(ax); K=np.array([[0,-ax[2],ax[1]],[ax[2],0,-ax[0]],[-ax[1],ax[0],0]]); return np.eye(3)+np.sin(a)*K+(1-np.cos(a))*K@K
def desc(b): L=[I(b)]; [L.append(j) for _ in range(12) for j in range(len(bones)) if par[j] in L and j not in L]; return L
order=[]; 
while len(order)<len(bones): [order.append(j) for j in range(len(bones)) if j not in order and (par[j]<0 or par[j] in order)]
def places(R):
    P=np.zeros((len(bones),3)); P[I("root")]=H[I("root")]
    for j in order: 
        if par[j]>=0: P[j]=P[par[j]]+R[par[j]]@(H[j]-H[par[j]])
    return P
SB=1.035; H=H*SB; R=np.tile(np.eye(3),(len(bones),1,1)); deg=np.radians; WID=.016
def turn(b,ax,a): L=desc(b); R[L]=exp(ax,deg(a))@R[L]
def places(R):
    P=np.zeros((len(bones),3)); P[I("root")]=H[I("root")]
    for j in order:
        if par[j]>=0: P[j]=P[par[j]]+R[par[j]]@(H[j]-H[par[j]])
    for S,sg in((".L",1),(".R",-1)): P[desc("upperarm01"+S),0]+=sg*WID; P[desc("upperarm01"+S),2]-=.026; P[I("shoulder01"+S),0]+=sg*WID*.6; P[I("shoulder01"+S),2]-=.017; P[I("clavicle"+S),2]-=.004
    return P
def aim(b,e,out,fw,sg):          # turns the bone so that it hangs `out` degrees sideways and `fw` forward
    P=places(R); a=P[I(e)]-P[I(b)]; a/=np.linalg.norm(a); t=np.array([sg*np.tan(deg(out)),-np.tan(deg(fw)),-1.]); t/=np.linalg.norm(t); ax=np.cross(a,t); turn(b,ax,np.degrees(np.arcsin(np.clip(np.linalg.norm(ax),0,1))))
turn("spine05",(1,0,0),1.5) if "spine05" in bones else 0; turn("spine01",(1,0,0),2.5)          # breast open
for S,sg,o1,f1,o2,f2,tw in((".L",1,15,-3,7,17,-18),(".R",-1,14,-2,6,20,-16)):
    aim("upperarm01"+S,"lowerarm01"+S,o1,f1,sg); aim("lowerarm01"+S,"wrist"+S,o2,f2,sg); P=places(R); a=P[I("wrist"+S)]-P[I("lowerarm01"+S)]
    Fm=z["hf_"+S[1].lower()]; pal=R[I("wrist"+S)]@Fm[:,1]; a/=np.linalg.norm(a); want=np.array([-sg*1.,.30,0]); p1=pal-a*(pal@a); w1=want-a*(want@a); an=np.degrees(np.arctan2(np.cross(p1,w1)@a,p1@w1)); turn("lowerarm02"+S,a,an*.5); turn("wrist"+S,a,an*.5); P=places(R); m=P[I("finger3-1"+S)]-P[I("wrist"+S)]; out=np.degrees(np.arctan2(m[0]*sg,-m[2])); fw=np.degrees(np.arctan2(-m[1],-m[2])); aim("wrist"+S,"finger3-1"+S,4.,12.,sg); print(S,"palm turned",an.round(),"hand was",out.round(),fw.round())
for S,sg,ou in((".L",1,2.2),(".R",-1,2.2)): aim("upperleg01"+S,"lowerleg01"+S,ou,1.,sg); aim("lowerleg01"+S,"foot"+S,ou*.6,-2.,sg); R[desc("foot"+S)]=exp((0,0,1),deg(sg*6.))
for b in("neck01","neck02","neck03","head"): R[I(b)]=np.eye(3)
P=places(R); G=np.tile(np.eye(4),(len(bones),1,1)); G[:,:3,:3]=R*SB; G[:,:3,3]=P-np.einsum("bij,bj->bi",R,H)
skin=lambda V,w:np.einsum("nb,bij,nj->ni",w,G[:,:3,:],np.c_[V,np.ones(len(V))],optimize=True)
B=skin(z["cv"].astype(float),z["cw"].astype(float)); dz=-B[:,2].min(); mx=(B[:,0].min()+B[:,0].max())/2*0; sh=np.array([-(P[I("foot.L")]+P[I("foot.R")])[0]/2,0,dz]); G[:,:3,3]+=sh; P+=sh; B+=sh
for n in("root","neck01","head","clavicle.L","upperarm01.L","lowerarm01.L","wrist.L","wrist.R","lowerleg01.L","lowerleg01.R","foot.L","foot.R"): print(n,P[I(n)].round(3))
w_=np.clip((.175-np.abs(B[:,0]-P[I('neck01'),0]))/.07,0,1); w_=w_*w_*(3-2*w_); B[:,2]-=np.clip(B[:,2]-1.495,0,None)*.52*w_          # the slope from neck to shoulder fits the slender neck
# ---- our head in the place of the old one
h=np.load(W+"zhouz/hd/head.npz"); ids=h["ids"]; M=np.load("/home/ec2-user/lab/zy2/d/bald_2_head.npz"); mv=M["v"].astype(float); hv=h["v"].astype(float); k=np.flatnonzero(h["lin"]==0); k=k[(hv[k,2]>-10)]; A,Bq=mv[ids[k]],hv[k]; w=np.ones(len(k))
for _ in range(6):
    ww=w/w.sum(); ma,mb=(A*ww[:,None]).sum(0),(Bq*ww[:,None]).sum(0); U,s,Vt=np.linalg.svd(((Bq-mb)*ww[:,None]).T@(A-ma)); Rh=U@np.diag([1,1,np.sign(np.linalg.det(U@Vt))])@Vt; e=np.linalg.norm((A-ma)@Rh.T+mb-Bq,axis=1); w=1/(1+(e/6.)**2)
print("new head on the old one: turned",np.degrees(np.arctan2(Rh[2,1],Rh[2,2])).round(1),"off mm",np.median(e).round(1)); Rh=np.eye(3); ma,mb=(A*ww[:,None]).sum(0),(Bq*ww[:,None]).sum(0); chin=M["ML"][152]; t=mb-ma; t[2]=-chin[2]+(0); print("shift mm",t.round(1))
T=np.eye(4); HM=np.eye(4); pit=B[(np.abs(B[:,0]-P[I("neck01"),0])<.006)&(B[:,2]>1.42)&(B[:,2]<1.56)]; pit=pit[pit[:,1]<P[I("neck01"),1]]; pz=pit[np.argmin(np.abs(pit[:,2]-1.5))]; HM[:3,3]=[P[I("neck01"),0],P[I("upperarm01.L"),1]-.012,P[I("neck01"),2]-.0465+.048+.0828]; T=np.linalg.inv(np.r_[np.c_[R[I("head")],P[I("head")]],[[0,0,0,1]]])@HM          # metres of the head's own frame -> world
hw=(mv/1000)@HM[:3,:3].T+HM[:3,3]; print("head from",hw[:,2].min().round(3),"to",hw[:,2].max().round(3),"chin",((chin/1000)@HM[:3,:3].T+HM[:3,3]).round(3))
np.savez("d/stand.npz",G=G,P=P,B=B.astype(np.float32),bf=z["cf"],bw=z["cw"],bones=z["bones"],par=par,HM=HM,headT=T,hw=hw.astype(np.float32)); 
if __name__=="__main__":
    sys.path[:0]=["/home/ec2-user/lab"]; from ras import raster; from PIL import Image; b=np.load("/home/ec2-user/lab/zy2/d/base.npz"); tr=b["tr"]; gone=(B[:,2]>1.545)&(np.abs(B[:,0])<.12); q=z["cf"]; q=q[~gone[q].any(1)]; V=np.r_[B,hw]; F=np.r_[q[:,[0,1,2]],q[:,[0,2,3]],tr+len(B)]; e=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); N=np.stack([np.bincount(F.ravel(),np.repeat(e[:,c],3),len(V)) for c in range(3)],1); N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12; o=[]
    for a in(0,90,180):
        a=np.radians(a); Ra=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]]); p=V@Ra.T; n=N@Ra.T; k=800/1.95; D,J,Bc=raster(np.c_[p[:,0]*k+165,790-p[:,2]*k,p[:,1]],F.astype(np.int64),330,800); m=J>=0; nn=(n[F[J[m]]]*Bc[m][...,None]).sum(1); nn*=np.where(nn[:,1:2]>0,-1,1); l=np.array([-.6,-.55,.55]); im=np.zeros((800,330))+50; im[m]=30+210*np.clip(nn@l/np.linalg.norm(l),0,1)**.8; o.append(im)
    Image.fromarray(np.concatenate(o,1).astype(np.uint8)).save("/tmp/cg/z/v.jpg",quality=88)
