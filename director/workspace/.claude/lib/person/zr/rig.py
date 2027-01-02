"""rig.py : skeleton of the figure, from recorded/generated motion (SOMA 77) to matrices of all bones; numpy only, used by cloth, hair and Blender.
Rig(c).take(npz,k,a,b,sec,...) -> G (frames,bones,4,4) world matrices that move rest points"""
import numpy as np, math
K77=['Hips','Spine1','Spine2','Chest','Neck1','Neck2','Head','HeadEnd','Jaw','LeftEye','RightEye','LeftShoulder','LeftArm','LeftForeArm','LeftHand']+['LeftHand'+f+str(i) for f in('Thumb',) for i in(1,2,3,'End')]+['LeftHand'+f+str(i) for f in('Index','Middle','Ring','Pinky') for i in(1,2,3,4,'End')]+['RightShoulder','RightArm','RightForeArm','RightHand']+['RightHand'+f+str(i) for f in('Thumb',) for i in(1,2,3,'End')]+['RightHand'+f+str(i) for f in('Index','Middle','Ring','Pinky') for i in(1,2,3,4,'End')]+['LeftLeg','LeftShin','LeftFoot','LeftToeBase','LeftToeEnd','RightLeg','RightShin','RightFoot','RightToeBase','RightToeEnd']
KI=K77.index; un=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12); S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
def exp(w):
    w=np.asarray(w,float); a=np.linalg.norm(w,axis=-1)[...,None,None]; x,y,z=np.moveaxis(w,-1,0); o=0*x; K=np.stack([np.stack([o,-z,y],-1),np.stack([z,o,-x],-1),np.stack([-y,x,o],-1)],-2); s=np.where(a<1e-8,1.,np.sin(a)/np.maximum(a,1e-12)); c=np.where(a<1e-8,.5,(1-np.cos(a))/np.maximum(a,1e-12)**2); return np.eye(3)+s*K+c*(K@K)
def log(R):
    c=np.clip((np.trace(R,axis1=-2,axis2=-1)-1)/2,-1,1); a=np.arccos(c); w=np.stack([R[...,2,1]-R[...,1,2],R[...,0,2]-R[...,2,0],R[...,1,0]-R[...,0,1]],-1); return w*np.where(a<1e-6,.5,a/np.maximum(2*np.sin(a),1e-9))[...,None]
def slerp(A,B,t): return A@exp(log(np.swapaxes(A,-1,-2)@B)*np.asarray(t)[...,None])
def between(a,b):
    a,b=un(a),un(b); v=np.cross(a,b); c=(a*b).sum(-1); o=0*c; K=np.stack([np.stack([o,-v[...,2],v[...,1]],-1),np.stack([v[...,2],o,-v[...,0]],-1),np.stack([-v[...,1],v[...,0],o],-1)],-2); return np.eye(3)+K+K@K/(1+c)[...,None,None]
def rz(a): c,s=np.cos(a),np.sin(a); o=0*c; return np.stack([np.stack([c,-s,o],-1),np.stack([s,c,o],-1),np.stack([o,o,o+1],-1)],-2)
B2=np.array([[1.,0,0],[0,0,-1],[0,1,0]])          # y up -> z up
def gf(x,s,ax=0):
    if s<=0: return x
    r=int(3*s)+1; k=np.exp(-.5*(np.arange(-r,r+1)/s)**2); k/=k.sum(); x=np.moveaxis(x,ax,0); y=np.concatenate([np.repeat(x[:1],r,0),x,np.repeat(x[-1:],r,0)]); o=sum(k[i]*y[i:i+len(x)] for i in range(2*r+1)); return np.moveaxis(o,0,ax)
class Rig:
    def __init__(s,f="b/char.npz"):
        z=np.load(f); s.z=z; s.bones=[str(x) for x in z["bones"]]; s.I=s.bones.index; s.par=z["parents"]; s.H,s.T=z["H"].astype(float),z["T"].astype(float); s.order=[]; 
        while len(s.order)<len(s.bones): [s.order.append(j) for j in range(len(s.bones)) if j not in s.order and(s.par[j]<0 or s.par[j] in s.order)]
        s.fps=24
        P=lambda b:s.H[s.I(b)]; s.leg=np.linalg.norm(P("upperleg01.L")-P("lowerleg01.L"))+np.linalg.norm(P("lowerleg01.L")-P("foot.L"))
    def soma(s,f,k):
        z=np.load(f); X=z["posed_joints"][k].astype(float)@B2.T; R=B2@z["global_rot_mats"][k].astype(float)@B2.T; c=z["foot_contacts"][k]; return X,R,c
    def take(s,f,k,a,b,sec,place=(0,0),yaw=0.,arms=None,smooth=1.,still=1.,mirror=False,lean=0.,step=1.,heel=.0):
        """a..b seconds of the source stretched on sec; place: where the hips stand in the first picture; yaw: turns the whole way (0 = walks/looks to -y)"""
        X,R,con=s.soma(f,k); 
        if mirror:
            sw=[KI(n.replace("Left","#").replace("Right","Left").replace("#","Right")) for n in K77]; X=X[:,sw]*[-1,1,1]; Mx=np.diag([-1.,1,1]); R=Mx@R[:,sw]@Mx; con=con[:,[3,4,5,0,1,2]]
        N=int(round(sec*s.fps)); t=(a+(b-a)*np.arange(N)/max(N-1,1))*30; t=np.clip(t,0,len(X)-1.001); i=t.astype(int); u=(t-i)[:,None]; X=X[i]*(1-u[...,None])+X[i+1]*u[...,None]; R=slerp(R[i],R[i+1],np.broadcast_to(u,R[i].shape[:2])); con=con[i]>.5
        if smooth: X=gf(X,smooth); W=gf(R,smooth); U,_,Vt=np.linalg.svd(W); R=U@Vt
        # facing of the first picture -> yaw
        f0=R[0,KI("Hips")]@np.array([0,-1.,0]); h0=math.atan2(f0[0],-f0[1]); Q=rz(np.radians(yaw)-h0) if yaw is not None else np.eye(3); hip0=X[0,KI("Hips")]*[1,1,0]; X=(X-hip0)@Q.T; R=Q@R
        sl=np.linalg.norm(X[0,KI("LeftLeg")]-X[0,KI("LeftShin")])+np.linalg.norm(X[0,KI("LeftShin")]-X[0,KI("LeftFoot")]); g=s.leg/sl; X=X*g*[step,step,1]; X[...,:2]+=np.array(place)
        s.X,s.R,s.con=X,R,con; n=len(s.bones); L=np.tile(np.eye(3),(N,n,1,1)); I=s.I; H,T=s.H,s.T; A=lambda b,d:between(T[I(b)]-H[I(b)] if d is not None else 0,d)
        rk=lambda n_:R[:,KI(n_)]
        Rg=np.tile(np.eye(3),(N,n,1,1)); done=set()
        def put(b,Rm): Rg[:,I(b)]=Rm; done.add(b)
        put("root",rk("Hips")); sp=[rk("Hips"),rk("Spine1"),rk("Spine2"),rk("Chest")]
        for b,(p,q,w) in dict(spine05=(0,1,.3),spine04=(0,1,1.),spine03=(1,2,1.),spine02=(2,3,.6),spine01=(2,3,1.)).items(): put(b,slerp(sp[p],sp[q],np.full(N,w)))
        for S in(".L",".R"): put("pelvis"+S,rk("Hips"))
        nk,hd=rk("Neck1"),rk("Head"); ch=sp[3]; put("neck01",slerp(ch,hd,np.full(N,.25))); put("neck02",slerp(ch,hd,np.full(N,.5))); put("neck03",slerp(ch,hd,np.full(N,.75))); put("head",hd)
        # arms: rest of the body mesh hangs down at 45 deg, rest of the motion is a T
        for S,sd,sg in((".L","Left",1.),(".R","Right",-1.)):
            ax=np.array([sg,0,0]); aa=lambda b0,b1:between(H[I(b1)]-H[I(b0)],ax)
            cl=slerp(ch,rk(sd+"Shoulder"),np.full(N,.8)); put("clavicle"+S,cl); put("shoulder01"+S,slerp(ch,rk(sd+"Shoulder"),np.full(N,1.)))
            # palm: in the T pose of the motion palms look down; ours by the frame of the hand
            Fm=s.z["hf_"+S[1].lower()]; A1=aa("upperarm01"+S,"lowerarm01"+S); A2=aa("lowerarm01"+S,"wrist"+S); y=A2@Fm[:,1]; tw=math.atan2(np.dot(np.cross(y,[0,0,-1.]),ax),np.dot(y,[0,0,-1.])); Ah=exp(ax*tw)@between(Fm[:,0],ax) if 0 else None
            y3=between(Fm[:,0],ax)@Fm[:,1]; tw3=math.atan2(np.dot(np.cross(y3,[0,0,-1.]),ax),np.dot(y3,[0,0,-1.])); Ah=exp(ax*tw3)@between(Fm[:,0],ax)
            Ru,Rf,Rh=rk(sd+"Arm"),rk(sd+"ForeArm"),rk(sd+"Hand")
            # the elbow bends in the plane of the mesh: twist of the upper arm so that the fold of the elbow faces the bend
            el=np.cross(H[I("lowerarm01"+S)]-H[I("upperarm01"+S)],H[I("wrist"+S)]-H[I("lowerarm01"+S)]); el=A1@el; el-=ax*(el@ax); want=np.array([0,0,1.])*(1 if sg>0 else -1)*-1; te=math.atan2(np.dot(np.cross(un(el),want),ax),np.dot(un(el),want)); s.te=np.degrees(te); s.tw=np.degrees(tw3); te=np.clip(te,-1.2,1.2)*0
            G1=Ru@(exp(ax*te)@A1); G3=Rf@(exp(ax*te)@A2); Gh=Rh@Ah
            put("upperarm01"+S,G1); put("upperarm02"+S,G1); put("lowerarm01"+S,G3)
            # turn of the wrist shared by the forearm
            d=log(np.swapaxes(G3,-1,-2)@Gh); axr=un(H[I("wrist"+S)]-H[I("lowerarm01"+S)]); tq=(d@axr)[...,None]*axr; put("lowerarm02"+S,G3@exp(tq*.5)); put("wrist"+S,Gh)
            for m in range(1,5): put(f"metacarpal{m}{S}",Gh)
            for a_ in range(1,6):
                for b_ in range(1,4): put(f"finger{a_}-{b_}{S}",Gh)
            dn=np.array([0,0,-1.]); C1=between(H[I("lowerleg01"+S)]-H[I("upperleg01"+S)],np.array([0,0,-1.])); C2=between(H[I("foot"+S)]-H[I("lowerleg01"+S)],dn); put("upperleg01"+S,rk(sd+"Leg")@C1); put("upperleg02"+S,rk(sd+"Leg")@C1); put("lowerleg01"+S,rk(sd+"Shin")@C2); put("lowerleg02"+S,rk(sd+"Shin")@C2)
            fd=T[I("toe3-3"+S)]-H[I("foot"+S)]; ya=math.atan2(fd[0],-fd[1]); put("foot"+S,rk(sd+"Foot")@rz(-ya+sg*np.radians(7)))
            for a_ in range(1,6):
                for b_ in range(1,4):
                    if f"toe{a_}-{b_}{S}" in s.bones: put(f"toe{a_}-{b_}{S}",rk(sd+"ToeBase")@rz(-ya+sg*np.radians(7)))
        assert len(done)==n,set(s.bones)-done
        s.Rg=Rg; s.N=N; s.P=np.zeros((N,n,3)); hip=X[:,KI("Hips")]; s.P[:,I("root")]=hip; s.place_(hip); s.feet(con,g); return s.G()
    def place_(s,hip):
        """joint places from the turned bones; the middle of both hip joints is where the motion has it"""
        for j in s.order:
            p=s.par[j]
            if p<0: s.P[:,j]=0; continue
            s.P[:,j]=s.P[:,p]+(s.Rg[:,p]@(s.H[j]-s.H[p]))
        m=(s.P[:,s.I("upperleg01.L")]+s.P[:,s.I("upperleg01.R")])/2; s.P+=(hip-m)[:,None]; s.hipz=None
    def feet(s,con,g):
        """soles on the ground, planted feet do not slide: two-bone IK"""
        I=s.I; N=s.N; H=s.H; an=[s.P[:,I("foot"+S)].copy() for S in(".L",".R")]; z0=H[I("foot.L")][2]
        # height: the lower ankle rests on the ground over the whole take
        low=np.minimum(an[0][:,2],an[1][:,2]); off=gf(low,8.)-z0; s.P[...,2]-=(gf(np.minimum(low,np.inf),6.)-z0)[:,None]*1.; an=[s.P[:,I("foot"+S)].copy() for S in(".L",".R")]
        for q,S in enumerate((".L",".R")):
            c=con[:,(0 if q==0 else 3)]|con[:,(1 if q==0 else 4)]; c=gf(c.astype(float),1.2)>.5; a=an[q]; t=a.copy(); i=0
            while i<N:
                if c[i]:
                    j=i
                    while j<N and c[j]: j+=1
                    t[i:j,:2]=np.median(a[i:j,:2],0); t[i:j,2]=np.maximum(z0,np.minimum(a[i:j,2],z0+.03)); i=j
                else: i+=1
            d=gf(t-a,2.0); d=np.where(c[:,None],t-a,d); d=gf(d,1.2); tg=a+d; tg[:,2]=np.maximum(tg[:,2],z0-.002)
            s.ik(S,tg)
            # flat sole while it stands
            f=s.Rg[:,I("foot"+S)]; fw=f@(s.T[I("toe3-3"+S)]-H[I("foot"+S)]); w=gf(c.astype(float),1.5)*(an[q][:,2]<z0+.05); fl=np.stack([fw[:,0],fw[:,1],0*fw[:,0]],1); rest=s.T[I("toe3-3"+S)]-H[I("foot"+S)]; yaw=np.arctan2(fl[:,0],-fl[:,1])-math.atan2(rest[0],-rest[1]); F2=rz(yaw); Rn=slerp(f,F2,w*.95); dR=Rn@np.swapaxes(f,-1,-2)
            for b in s.bones:
                if b.endswith(S) and(b.startswith("foot") or b.startswith("toe")): s.Rg[:,I(b)]=dR@s.Rg[:,I(b)] if b.startswith("foot") else slerp(dR@s.Rg[:,I(b)],F2,w*.95)
        s.fix()
    def ik(s,S,tg):
        I=s.I; H=s.H; h=s.P[:,I("upperleg01"+S)]; k=s.P[:,I("lowerleg01"+S)]; a=s.P[:,I("foot"+S)]; l1=np.linalg.norm(H[I("lowerleg01"+S)]-H[I("upperleg01"+S)]); l2=np.linalg.norm(H[I("foot"+S)]-H[I("lowerleg01"+S)]); d=tg-h; L=np.linalg.norm(d,axis=1); Lc=np.minimum(L,(l1+l2)*.9985); u=un(d); fw=un(s.Rg[:,I("root")]@np.array([0,-1.,0])); pole=un((k-(h+a)/2)*1.+fw*.06); pole=un(pole-u*(pole*u).sum(1,keepdims=True)); ca=np.clip((l1*l1+Lc*Lc-l2*l2)/(2*l1*Lc),-1,1); kn=h+u*(l1*ca)[:,None]+pole*(l1*np.sqrt(1-ca**2))[:,None]; an=h+u*Lc[:,None]
        Q1=between(k-h,kn-h); Q2=between(a-k,an-kn)
        for b in("upperleg01","upperleg02"): s.Rg[:,I(b+S)]=Q1@s.Rg[:,I(b+S)]
        for b in("lowerleg01","lowerleg02"): s.Rg[:,I(b+S)]=Q2@s.Rg[:,I(b+S)]
        s.fix()
    def fix(s):
        r=s.P[:,s.I("root")].copy()
        for j in s.order:
            p=s.par[j]; s.P[:,j]=r if p<0 else s.P[:,p]+(s.Rg[:,p]@(s.H[j]-s.H[p]))
    def armik(s,S,wrist,palm=None,point=None,w=None,elbow=None):
        """hand to a place (frames,3) with its palm and fingers looking somewhere; w (frames) how much"""
        I=s.I; H=s.H; N=s.N; w=np.ones(N) if w is None else np.asarray(w,float); h=s.P[:,I("upperarm01"+S)]; k=s.P[:,I("lowerarm01"+S)]; a=s.P[:,I("wrist"+S)]; tg=a+(np.asarray(wrist)-a)*w[:,None]; l1=np.linalg.norm(H[I("lowerarm01"+S)]-H[I("upperarm01"+S)]); l2=np.linalg.norm(H[I("wrist"+S)]-H[I("lowerarm01"+S)]); d=tg-h; L=np.linalg.norm(d,axis=1); Lc=np.minimum(L,(l1+l2)*.997); u=un(d); sg=1 if S==".L" else -1; ch=s.Rg[:,I("spine01")]; dirp=ch@np.array([sg*.55,.35,-1.]) if elbow is None else ch@np.array([elbow[0]*sg,elbow[1],elbow[2]]); pole=un(k-(h+a)/2)*(1-w[:,None])*.15+un(dirp)*(w[:,None]+.02); pole=un(pole-u*(pole*u).sum(1,keepdims=True)); ca=np.clip((l1*l1+Lc*Lc-l2*l2)/(2*l1*Lc),-1,1); kn=h+u*(l1*ca)[:,None]+pole*(l1*np.sqrt(1-ca**2))[:,None]; an=h+u*Lc[:,None]; Q1=between(k-h,kn-h); Q2=between(a-k,an-kn)
        for b in("upperarm01","upperarm02"): s.Rg[:,I(b+S)]=Q1@s.Rg[:,I(b+S)]
        G3=Q2@s.Rg[:,I("lowerarm01"+S)]; Gh=Q2@s.Rg[:,I("wrist"+S)]
        if palm is not None:
            Fm=s.z["hf_"+S[1].lower()]; pt=un(np.broadcast_to(np.asarray(point,float),(N,3))); pa=np.broadcast_to(np.asarray(palm,float),(N,3)); pa=un(pa-pt*(pa*pt).sum(1,keepdims=True)); Z=np.cross(pt,pa)*np.linalg.det(Fm)*1.; Z=np.where(((np.cross(Fm[:,0],Fm[:,1])@Fm[:,2])>0),np.cross(pt,pa),-np.cross(pt,pa)); Rt=np.stack([pt,pa,Z],-1)@Fm.T; Gh=slerp(Gh,Rt,w)
        axr=un(H[I("wrist"+S)]-H[I("lowerarm01"+S)]); d=log(np.swapaxes(G3,-1,-2)@Gh); tq=(d@axr)[...,None]*axr; s.Rg[:,I("lowerarm01"+S)]=G3@exp(tq*.12); s.Rg[:,I("lowerarm02"+S)]=G3@exp(tq*.62)
        for b in s.bones:
            if b.endswith(S) and(b.startswith("wrist") or b.startswith("metac") or b.startswith("finger")): s.Rg[:,I(b)]=Gh
        s.fix()
    def turn(s,b,w):
        """extra turn (frames,3) rotation vector in the bone's own rest axes, for head and neck: x nod, z turn; b in head"""
        for n,k in(("neck01",.2),("neck02",.45),("neck03",.7),("head",1.)): s.Rg[:,s.I(n)]=s.Rg[:,s.I(n)]@exp(np.asarray(w)*k)
        s.fix()
    def tpose(s,drop=0.):
        """arms level to both sides (drop: degrees below level); one frame"""
        n=len(s.bones); I=s.I; H=s.H; s.N=1; Rg=np.tile(np.eye(3),(1,n,1,1)); s.Rg=Rg
        for S,sg in((".L",1.),(".R",-1.)):
            ax=np.array([sg*math.cos(math.radians(drop)),0,-math.sin(math.radians(drop))]); aa=lambda a,b:between(H[I(b+S)]-H[I(a+S)],ax); Fm=s.z["hf_"+S[1].lower()]; y3=between(Fm[:,0],ax)@Fm[:,1]; dn=np.array([0,-.55,-.83]); dn=dn-ax*(dn@ax); tw=math.atan2(np.dot(np.cross(y3,dn),ax),np.dot(y3,dn)); Ah=exp(ax*tw)@between(Fm[:,0],ax); G1,G3=aa("upperarm01","lowerarm01"),aa("lowerarm01","wrist"); lf=exp(np.array([0,-sg*math.radians(9*(1-drop/45)),0]))
            for b,M in(("clavicle",lf),("shoulder01",lf),("upperarm01",G1),("upperarm02",G1),("lowerarm01",G3)): Rg[0,I(b+S)]=M
            axr=un(H[I("wrist"+S)]-H[I("lowerarm01"+S)]); d=log(G3.T@Ah); tq=(d@axr)*axr; Rg[0,I("lowerarm02"+S)]=G3@exp(tq*.5)
            for b in s.bones:
                if b.endswith(S) and(b.startswith("wrist") or b.startswith("metac") or b.startswith("finger")): Rg[0,I(b)]=Ah
        s.P=np.zeros((1,n,3)); s.P[:,I("root")]=H[I("root")]; s.fix(); return s.G()
    def G(s):
        M=np.zeros((s.N,len(s.bones),4,4)); M[...,:3,:3]=s.Rg; M[...,:3,3]=s.P-np.einsum("fbij,bj->fbi",s.Rg,s.H); M[...,3,3]=1; return M
def skin(V,W,G,k=8):
    """V (n,3), W (n,b) weights, G (b,4,4)"""
    A=np.einsum("nb,bij->nij",W,G[:,:3,:]); return np.einsum("nij,nj->ni",A[:,:,:3],V)+A[:,:,3]
if __name__=="__main__":
    from PIL import Image,ImageDraw; import sys; z=np.load("b/char.npz"); R=Rig(); F=z["cf"]; W=z["cw"].astype(float); V=z["cv"].astype(float); sys.path.insert(0,"/home/ec2-user/lab"); from ras import raster
    f,k=sys.argv[1],int(sys.argv[2]); a,b=float(sys.argv[3]),float(sys.argv[4]); G=R.take(f"../out/act_nb/{f}.npz",k,a,b,b-a); print("arm twist",R.te,R.tw,"frames",R.N); w,h=240,470; q=8; im=Image.new("RGB",(w*4,h*2)); t3=np.concatenate([F[:,[0,1,2]],F[:,[0,2,3]]])
    for j,i in enumerate(np.linspace(0,R.N-1,4).astype(int)):
        P=skin(V,W,G[i]); c=P[:,:2].mean(0)
        for r,an in enumerate((0,np.radians(70))):
            x=(P[:,0]-c[0])*np.cos(an)+(P[:,1]-c[1])*np.sin(an); y=-(P[:,0]-c[0])*np.sin(an)+(P[:,1]-c[1])*np.cos(an); s=225; Q=np.c_[w/2+x*s,h-20-P[:,2]*s,y]; D,ix,ba=raster(Q.astype(float),t3.astype(np.int64),w,h); N=np.cross(P[t3[:,1]]-P[t3[:,0]],P[t3[:,2]]-P[t3[:,0]]); N=un(N); nx=N[:,0]*np.cos(an)+N[:,1]*np.sin(an); ny=-N[:,0]*np.sin(an)+N[:,1]*np.cos(an); l=np.clip(-ny*.6+nx*.35+N[:,2]*.35,0,1)*.75+.2; A=np.where(ix[...,None]>=0,(l[np.maximum(ix,0)]*255)[...,None],60).astype(np.uint8).repeat(3,2); im.paste(Image.fromarray(A),(j*w,r*h))
    im.save("/tmp/cg/rg.jpg",quality=80)
