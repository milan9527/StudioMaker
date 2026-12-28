"""A recorded person moves her: walk and stop, then standing and talking, feet nailed to the floor, arms that reach where a gesture needs them.
Writes mo.npz with world rotations and places of every part, bend of the toes and of all fingers, per frame."""
import sys,math,json; import numpy as np; from pathlib import Path; from bvh import load; from scipy.spatial.transform import Rotation as Ro,Slerp; import fingers
FPS=24; Hz=np.load("out/hero.npz"); U=__import__("who").UF; J={str(k):x.astype(float)*U for k,x in zip(Hz["jnames"],Hz["joints"])}; GR=float(Hz["bv"][:,2].min()*U); HA=dict(np.load("out/hands_hero.npz"))
M=np.array([[1,0,0],[0,0,-1],[0,1,0.]]); un=lambda v: v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9); S5=lambda u: (lambda c: c**3*(c*(6*c-15)+10))(np.clip(u,0,1)); S3=lambda u: (lambda c: c*c*(3-2*c))(np.clip(u,0,1))
def sm(a,w):
    a=np.asarray(a,float); b=a.reshape(len(a),-1); k=np.hanning(w+2)[1:-1]; k/=k.sum(); q=np.pad(b,((w//2,w//2),(0,0)),"edge"); return np.stack([np.convolve(q[:,i],k,"valid") for i in range(b.shape[1])],1).reshape(a.shape)
def smR(R,w): return Ro.from_matrix(unR(sm(R,w))).as_matrix()
def unR(R): u,_,v=np.linalg.svd(R); return u@v
rx=lambda a: Ro.from_euler("x",a).as_matrix(); rz=lambda a: Ro.from_euler("z",a).as_matrix()
LT,LS=np.linalg.norm(J["hip_l"]-J["kn_l"]),np.linalg.norm(J["kn_l"]-J["an_l"]); LEG=LT+LS; A1,A2=np.linalg.norm(J["sh_l"]-J["el_l"]),np.linalg.norm(J["el_l"]-J["wr_l"]); PELH=J["pelvis"][2]-GR; ANH=J["an_l"][2]-GR; 
_v=Hz["bv"].astype(float)*U; _nm=[str(x) for x in Hz["names"]]; FY={}; _b,_h=[],[]
for _s in "lr":          # how the feet stand in the model: turned out, long or short
    _k=(Hz["bw"][:,_nm.index("foot_"+_s)]>.6)&(_v[:,2]<GR+.05*U/1.88); _p=_v[_k][:,:2]; _c=_p.mean(0); _w,_V=np.linalg.eigh(np.cov((_p-_c).T)); _d=_V[:,1]*(-1 if _V[1,1]>0 else 1); FY[_s]=math.atan2(_d[0],-_d[1]); _t=(_p-J["an_"+_s][:2])@_d; _b.append(np.percentile(_t,99)*.52); _h.append(-np.percentile(_t,1)*.93)
BALL,HEEL=float(np.mean(_b)),float(np.mean(_h)); print("feet turned out by",{k:round(math.degrees(x)) for k,x in FY.items()},"ball",round(BALL,3),"heel",round(HEEL,3)); STEP=.86; LINE=.90; HIPS=1.0; BOB=.9
def take(name,a,b,n,yaw=None):
    """n frames of a recording between two moments, in her frame (left, back, up), facing -y on the whole, in her size."""
    at,tu=load(Path(__file__).parent/"motion"/f"{name}.bvh",120); T=np.linspace(a,b,n); e_=9.3;  T=(a+(e_-a)*(1-np.abs(((T-a)/(e_-a))%2-1)) if name=='18_08' and T.max()>e_ else T)*120; i=np.clip(np.floor(T).astype(int),0,len(at["Hips"])-2); f=T-i; k=LEG/sum(np.linalg.norm(at[p]-at[q],axis=1).mean() for p,q in(("LeftUpLeg","LeftLeg"),("LeftLeg","LeftFoot")))
    P=lambda j: (at[j][i]*(1-f[:,None])+at[j][i+1]*f[:,None])@M.T*k; R=lambda j: np.einsum("ab,nbc,cd->nad",M,unR(tu[j][i]*(1-f[:,None,None])+tu[j][i+1]*f[:,None,None]),M.T)
    h=R("Hips"); fw=-h[:,:,1]; y0=math.atan2(fw[:,0].mean(),-fw[:,1].mean()) if yaw is None else yaw; Z=rz(-y0)
    names=dict(hips="Hips",chest="Spine1",head="Head",sh_l="LeftArm",el_l="LeftForeArm",wr_l="LeftHand",sh_r="RightArm",el_r="RightForeArm",wr_r="RightHand",an_l="LeftFoot",an_r="RightFoot",ball_l="LeftToeBase",ball_r="RightToeBase"); return {q:P(j)@Z.T for q,j in names.items()},{q:np.einsum("ab,nbc->nac",Z,R(j)) for q,j in names.items()}
def calm(R,keep=.25,amp=1.):
    """Takes the way this person holds himself out of a recording and leaves how he moves."""
    m=Ro.from_matrix(R).mean(); d=Ro.from_matrix(R)*m.inv(); return (Ro.from_rotvec(d.as_rotvec()*amp)*Ro.from_rotvec(m.as_rotvec()*keep)).as_matrix()
def mix(a,b,w): r=Ro.from_matrix(a); d=(r.inv()*Ro.from_matrix(b)).as_rotvec(); return (r*Ro.from_rotvec(d*np.asarray(w)[:,None])).as_matrix()
def build(perf,W=3.4):
    TK=perf["tracks"]; N=len(TK["nod"]); t=np.arange(N)/FPS
    # ------- the way: slow walk that comes to a stop; then a person who stands and talks
    nw=int(3.25*FPS); Pw,Rw=take("16_34",.02,2.86,nw); ns=N-nw+18; Ps,Rs=take("18_08",perf.get("stand",2.7),perf.get("stand",2.7)+ns/FPS*.82,ns); e0=nw-18; hold=lambda x: np.concatenate([x,np.repeat(x[-1:],N-nw,0)]); late=lambda x: np.concatenate([np.repeat(x[:1],e0,0),x]); w=S5((t-e0/FPS)/.95)
    hold2=lambda R: hold(R)
    hipR=mix(hold(calm(Rw["hips"],.0,HIPS)),late(smR(calm(Rs["hips"],.12,.40),25)),w); chR=mix(hold(calm(Rw["chest"],.0)),late(smR(calm(Rs["chest"],.10,.30),25)),w); hdR=mix(hold(calm(Rw["head"],.0,.9)),late(smR(calm(Rs["head"],.0,.15),25)),w); hipR,chR,hdR=smR(hipR,5),smR(chR,5),smR(hdR,7)
    q=Pw["hips"]; way=hold((q-q[-1])*np.array([STEP,STEP,1])); way[:,:2]=sm(way[:,:2],5); sway=late(Ps["hips"]-Ps["hips"][:12].mean(0)); sway=sm(sway,25)*np.array([.40,.30,.3]); P=way.copy(); P[:,2]=(way[:,2]); P+=sway*w[:,None]*S5((t-e0/FPS-.2)/1.2)[:,None]
    foot0=lambda s: hold((Pw["an_"+s]-q[-1])*np.array([LINE,STEP,1]))
    # ------- feet: from the recording, then nailed down wherever they stand
    F={}; hp=np.array([0,0,0.])
    for s,sg in(("l",1),("r",-1)):
        R=hold(Rw["an_"+s]); a=foot0(s); b=hold((Pw["ball_"+s]-q[-1])*np.array([LINE,STEP,1])); d=hold(Pw["ball_"+s]-Pw["an_"+s]); pit=np.arctan2(-(d[:,2]),np.hypot(d[:,0],d[:,1])); pit0=np.median(pit[nw-8:nw]); low=np.minimum(a[:,2]-np.median(a[nw-8:nw,2]),b[:,2]-np.median(b[nw-8:nw,2])); pitch=sm(pit-pit0,5); yaw=np.arctan2(d[:,0],-d[:,1]); vb=np.r_[0,np.linalg.norm(np.diff(b[:,:2],axis=0),axis=1)]*FPS; va=np.r_[0,np.linalg.norm(np.diff(a[:,:2],axis=0),axis=1)]*FPS
        down=((np.minimum(va,vb)<.33)&(low<.035)); 
        for _ in range(1):          # no flicker
            i=0
            while i<N:
                j=i
                while j<N and down[j]==down[i]: j+=1
                if j-i<4 and i>0 and j<N: down[i:j]=down[i-1]
                i=j
        F[s]=dict(a=a,yaw=yaw,pitch=pitch,down=down,low=np.maximum(low,0),runs=[])
        i=0
        while i<N:
            j=i
            while j<N and down[j]==down[i]: j+=1
            if down[i]: F[s]["runs"].append((i,j))
            i=j
        print(s,"stands",[(round(i/FPS,2),round(j/FPS,2)) for i,j in F[s]["runs"]],"pitch",np.degrees(pitch).min().round(),np.degrees(pitch).max().round(),"yaw",np.degrees(yaw[[0,nw-1]]).round())
    base=np.mean([F[s]["a"][-1] for s in "lr"],0)
    for s,sg in(("l",1),("r",-1)):
        f=F[s]; yaw=np.convolve(np.pad(f["yaw"],4,"edge"),np.ones(9)/9,"valid"); yaw=np.clip(yaw,math.radians(-4 if sg>0 else -11),math.radians(11 if sg>0 else 4)); pitch=np.clip(f["pitch"],math.radians(-19),math.radians(40)); a=f["a"].copy(); a[:,0]+=sg*.012; toe=np.zeros(N); ank=np.zeros((N,3)); off=np.full((N,2),np.nan)
        for i,j in f["runs"]:
            m=slice(max(i,(i+j)//2-3),(i+j)//2+3) if j<N else slice(min(i+6,N-1),min(i+16,N)); yaw[i:j]=np.median(yaw[m]); mid=range(i,j); flat=np.abs(np.degrees(pitch[i:j]))<5; pitch[i:j]=np.where(flat,pitch[i:j]*(np.abs(np.degrees(pitch[i:j]))/5)**1.5,pitch[i:j])
            if j==N: pitch[i:j]*=1-S3((np.arange(i,j)-i-2)/8.)
        pitch=sm(pitch,3)
        def pose(i):
            """Ankle over the point the foot turns on, and the height it then has."""
            A=pitch[i]; Rf=rz(yaw[i])@rx(A); pv=np.array([0,-BALL,-ANH]) if A>0 else np.array([0,HEEL,-ANH]); return Rf@(-pv),rz(yaw[i])@(pv*np.array([1,1,0]))
        for i in range(N): up,pv=pose(i); ank[i,2]=up[2]; off[i]=(-(rz(yaw[i])@rx(pitch[i])@(-np.array([0,-BALL if pitch[i]>0 else HEEL,-ANH])))+0)[:2]*-1; ank[i,:2]=a[i,:2]
        piv=lambda i: ank[i,:2]-off[i]          # the point on the floor
        cor=np.full((N,2),np.nan)
        for i,j in f["runs"]:
            # the flat foot's own place; heel and ball are fixed distances from it
            c=[]; 
            for k in range(i,j): loc=(rz(yaw[k])@np.array([0,-BALL if pitch[k]>0 else HEEL,0]))[:2]; c.append(piv(k)-loc)
            c=np.array(c); fl=c[len(c)//3:max(len(c)//3+1,2*len(c)//3)] if j<N else c[4:14]; spot=np.median(fl if len(fl) else c,0)
            if j==N and f["runs"]: pass
            for k in range(i,j): loc=(rz(yaw[k])@np.array([0,-BALL if pitch[k]>0 else HEEL,0]))[:2]; cor[k]=spot+loc+off[k]-ank[k,:2]
        ok=~np.isnan(cor[:,0]); idx=np.arange(N); g=np.stack([np.interp(idx,idx[ok],cor[ok,c]) for c in(0,1)],1); g=np.where(ok[:,None],cor,sm(g,3)); ank[:,:2]+=g; lift=np.where(f["down"],0,f["low"]); lift=np.maximum(lift,0); lift=sm(lift,3)*(~f["down"])*1.0; ank[:,2]+=lift
        toe=np.where(f["down"],np.maximum(pitch,0),0); toe=sm(toe,3)*.85; F[s].update(ank=ank,yawf=yaw,pit=pitch,toe=toe)
        v=np.linalg.norm(np.diff(ank,axis=0),axis=1)*FPS; print(s,"ankle speed max",v.max().round(2),"correction cm",np.abs(g).max(0).round(3)*100)
    # keep the feet out of each other
    d=F["l"]["ank"][:,0]-F["r"]["ank"][:,0]; print("feet apart min",d.min().round(3)); 
    gap=np.maximum(.086-d,0); close=np.abs(F["l"]["ank"][:,1]-F["r"]["ank"][:,1])<.27          # only while they pass each other
    if close.any(): add=gap[close].max()/2; F["l"]["ank"][:,0]+=add; F["r"]["ank"][:,0]-=add; print("moved apart",round(add,3))
    # ------- the hips: as recorded, only as high as the legs reach
    lvl=PELH-.006; Pz=lvl+np.minimum(P[:,2],.0)*BOB; need=np.full(N,9.); hipR=np.array(hipR); cen=np.mean([F[s]["ank"][-1,:2] for s in "lr"],0); PX=P[:,:2]-P[-1,:2]*0; PX=PX-(PX[nw-2]-cen)+np.array([0,-.010]); mv0=np.array([0,-.053])-PX[int(4.2*FPS):].mean(0); PX=PX+mv0
    for s in 'lr': F[s]['ank'][:,:2]+=mv0
 
    for i in range(N):
        for s in "lr": h=np.r_[PX[i],0]+hipR[i]@(J["hip_"+s]-J["pelvis"]); r=np.hypot(*(h-F[s]["ank"][i])[:2]); need[i]=min(need[i],F[s]["ank"][i,2]+math.sqrt(max((.997*LEG)**2-r*r,.01))-h[2])
    z=np.minimum(Pz,need); lo=np.array([z[max(0,i-2):i+3].min() for i in range(N)]); z=np.minimum(sm(lo,7),need+.003); PP=np.c_[PX,z]; print("hips z",z[:nw:6].round(3),"stand",z[-1].round(3))
    return dict(N=N,t=t,nw=nw,w=w,P=PP,hip=hipR,chest=chR,head=hdR,F=F,arms=(Pw,Ps,Rw,Rs,e0,hold,late))
def least(a,b): c=np.cross(a,b); n=np.linalg.norm(c); return Ro.from_rotvec(c/max(n,1e-9)*math.atan2(n,a@b)).as_matrix()
def frame(d,f): d=un(d); a=un(np.cross(f,d)); return np.stack([d,a,np.cross(d,a)],1)
def ik(sh,wr,pole):
    d=wr-sh; D=np.clip(np.linalg.norm(d),abs(A1-A2)+.01,(A1+A2)*.997); u=un(d); c=(A1*A1+D*D-A2*A2)/(2*A1*D); s_=math.sqrt(max(1-c*c,0)); p=un(pole-u*(pole@u)); el=sh+u*A1*c+p*A1*s_; return el,sh+u*D
BV=Hz["bv"].astype(float)*U; TW=Hz["bw"][:,1]>.5
def surf(x,z):
    """How far the front of the body stands out at a place; the nearest place that exists."""
    for r in(.022,.035,.055,.09,.2):
        k=TW&(np.abs(BV[:,0]-x)<r)&(np.abs(BV[:,2]-z)<r)
        if k.any(): return BV[k,1].min()
    return -.12
WIDE=lambda z: float(np.interp(z,[-.14,0,.05,.08,.12,.16,.2,.32,.44],[.176,.163,.163,.146,.133,.119,.108,.118,.145]))
# a gesture: where the wrist is (in the rest frame of the trunk), where the fingers point, where the palm looks, where the elbow goes. Written for the left hand; the right one is its mirror.
def gestures():
    c=lambda x,z,o: np.array([x,surf(x,z)-o,z]); G={}
    L=un(np.array([-.80,-.06,.52])); m=c(.012,J['sh_l'][2]-.052,.020); G["heart"]=(m-L*.088+np.array([0,-.012,0]),L,np.array([.02,1,.10]),np.array([.75,-.25,-.75]))
    G["count"]=(np.array([.225,-.315,.325]),un(np.array([-.05,-.20,1.])),np.array([.10,-1.,-.18]),np.array([.55,.35,-1.]))
    G["offer"]=(np.array([.255,-.335,.165]),un(np.array([.30,-.93,.10])),np.array([-.30,.05,1.]),np.array([.5,.5,-1.]))
    up_=J['pelvis'][2]-.009; yb=surf(.0,.105+up_)-.024; G["fold_l"]=(np.array([.098,yb+.012,.128+up_]),un(np.array([-.93,-.20,-.20])),np.array([-.16,.95,-.12]),np.array([.85,.35,-.75])); G["fold_r"]=(np.array([.098,yb-.026,.140+up_]),un(np.array([-.93,-.12,-.26])),np.array([-.10,.97,-.10]),np.array([.85,.35,-.75])); G["sleeve"]=(np.array([.10,-.30,.12]),un(np.array([-.75,-.55,.12])),np.array([-.25,.75,-.35]),np.array([.8,.2,-.7])); return G
MIR=np.array([-1,1,1.])
def spring(goal,om=13.,ze=.78):
    x=goal[0].copy(); v=np.zeros_like(x); o=[]
    for g in goal:
        for _ in range(4): dt=1/FPS/4; v=v+dt*(om*om*(g-x)-2*ze*om*v); x=x+dt*v
        o.append(x.copy())
    return np.array(o)
def compose(perf,score,B):
    """score: {'l': [(from, there, until, gone, gesture, hand pose, ...)], ..}, fingers: {'l': [(time, pose)]}"""
    TK=perf["tracks"]; N,t,w=B["N"],B["t"],B["w"]; Pw,Ps,Rw,Rs,e0,hold,late=B["arms"]; R={k:np.zeros((N,3,3)) for k in("pelvis","torso","head","arm_l","fore_l","hand_l","arm_r","fore_r","hand_r","leg_l","shin_l","foot_l","leg_r","shin_r","foot_r")}; X={k:np.zeros((N,3)) for k in R}; G=gestures(); br=np.sin(2*math.pi*t/3.7); E=lambda a,b,c: Ro.from_euler("YXZ",[b,a,c],degrees=True).as_matrix()
    for i in range(N):
        R["pelvis"][i]=B["hip"][i]; R["torso"][i]=B["chest"][i]@rx(math.radians(2.0+(.6-.25*w[i])*br[i]+TK["lean"][i]*.25)); X["pelvis"][i]=X["torso"][i]=B["P"][i]
        m=Ro.from_matrix(R["torso"][i]); half=Ro.from_rotvec(m.as_rotvec()*.45).as_matrix(); hd=Ro.from_matrix(B["head"][i]).as_rotvec()*.55; R["head"][i]=half@Ro.from_rotvec(hd).as_matrix()@Ro.from_euler("xyz",[TK["nod"][i],TK["tilt"][i],TK["turn"][i]],degrees=True).as_matrix(); X["head"][i]=X["torso"][i]+R["torso"][i]@(J["neck"]-J["pelvis"])
        for s in "lr":
            f=B["F"][s]; h=X["pelvis"][i]+R["pelvis"][i]@(J["hip_"+s]-J["pelvis"]); a=f["ank"][i]; y=f["yawf"][i]*.6; fw=np.array([math.sin(y),-math.cos(y),0]); d=a-h; D=min(np.linalg.norm(d),LEG*.9995); u=un(d); c=(LT*LT+D*D-LS*LS)/(2*LT*D); s_=math.sqrt(max(1-c*c,0)); p=un(fw-u*(fw@u)); kn=h+u*LT*c+p*LT*s_
            for part,j0,j1,d1,o_ in(("leg_","hip_","kn_",kn-h,h),("shin_","kn_","an_",a-kn,kn)): R[part+s][i]=frame(d1,fw)@frame(J[j1+s]-J[j0+s],np.array([0,-1.,0])).T; X[part+s][i]=o_
            R["foot_"+s][i]=rz(f["yawf"][i])@rx(f["pit"][i])@rz(-FY[s]*(1 if abs(FY[s])>.12 else 0)); X["foot_"+s][i]=X["shin_"+s][i]+R["shin_"+s][i]@(J["an_"+s]-J["kn_"+s])
    lift={}
    for s,sg in(("l",1),("r",-1)):
        loc=lambda Q,Rc,a,b: np.einsum("nba,nb->na",Rc["chest"],Q[b+s]-Q[a+s]); cw,cs=Ro.from_matrix(Rw["chest"]).mean().as_matrix(),Ro.from_matrix(Rs["chest"]).mean().as_matrix(); ua=un(hold(un(loc(Pw,Rw,"sh_","el_")))*(1-w[:,None])+late(un(loc(Ps,Rs,"sh_","el_")))*w[:,None]); fa=un(hold(un(loc(Pw,Rw,"el_","wr_")))*(1-w[:,None])+late(un(loc(Ps,Rs,"el_","wr_")))*w[:,None]); ua,fa=un(sm(ua,5)),un(sm(fa,7)); SH=J["sh_"+s]; lifts=[]
        ab=np.zeros(N)
        for i in range(N):          # sleeves and skirt are wider than the recorded person's clothes
            for k in range(30):
                T_=lambda v,g: Ro.from_euler("y",-sg*math.radians(1.5*k)*g).apply(v); u_,f_=T_(ua[i],1.),T_(fa[i],.60); e_=SH+A1*u_; h_=e_+A2*f_; tp=h_+f_*.12; bad=0
                for q,ad in((e_,.040),(e_*.65+h_*.35,.038),(e_*.3+h_*.7,.032),(h_,.030),(h_*.5+tp*.5,.024),(tp,.020)): bad=max(bad,1-math.hypot((q[0]-J["pelvis"][0])/(WIDE(q[2])+ad),(q[1]+.075)/(.142+ad)))
                if bad<=0: break
            ab[i]=k
        ab=sm(np.array([ab[max(0,i-2):i+3].max() for i in range(N)]),9); lift[s]=ab.max()*1.5; HL_,HN_,HS_=[HA[s+k] for k in("_L","_N","_S")]; sgn=np.sign(np.dot(np.cross(HL_,HN_),HS_)); Hr=np.stack([HL_,HN_,HS_],1)
        def hand(L,Nn): L=un(L); Q=un(Nn-L*(Nn@L)); return np.stack([L,Q,np.cross(L,Q)*sgn],1)@Hr.T
        el=np.zeros((N,3)); wr=np.zeros((N,3)); HR=np.zeros((N,3,3)); lag=np.maximum(np.arange(N)-2,0)
        for i in range(N): T_=lambda v,g: Ro.from_euler("y",-sg*math.radians(1.5*ab[i])*g).apply(v); u_,f_=T_(ua[i],1.),T_(fa[i],.60); el[i]=SH+A1*u_; wr[i]=el[i]+A2*f_; fl=T_(fa[lag[i]],.60); HR[i]=hand(un(fl*.8+np.array([.02*sg,-.03,-.42])),np.array([-1*sg,.30,-.05]))
        pole=el-SH; ax=un(wr-SH); pole=un(pole-ax*(pole*ax).sum(1,keepdims=True)); weak=np.linalg.norm(np.cross(el-SH,ax),axis=1)[:,None]; pole=un(pole*np.clip(weak/.03,.0,1)+np.array([.35*sg,.8,-.15])*.6*(1-np.clip(weak/.05,0,1)))
        for a0,a1,a2,a3,name in score[s]:
            g=G[name]; tgt,Lg,Ng,Pg=[q*(MIR if s=="r" else 1) for q in g]; tgt=tgt.copy(); tgt[0]+=(J["pelvis"][0]*2 if s=="r" else 0); e=S5((t-a0)/(a1-a0))*(1-S5((t-a2)/(a3-a2))); eo=S5((t-a0-.10)/(a1-a0))*(1-S5((t-a2-.05)/(a3-a2))); live=np.stack([.006*np.sin(t*1.7+1),.004*np.sin(t*2.3),.008*np.sin(t*1.25+2)+.003*br],1)*(0.35 if name=="heart" else 1)
            arc=np.sin(math.pi*np.clip(e,0,1))[:,None]*np.array([.055*sg,-.060,.0]); wr=wr*(1-e[:,None])+(tgt+live)*e[:,None]+arc; pole=un(pole*(1-e[:,None])+un(Pg)*e[:,None]); HR=mix(HR,np.repeat(hand(Lg,Ng)[None],N,0),eo)
        tws=[]; keep=[]
        for i in range(N):
            sh=SH.copy(); e_,w_=ik(sh,wr[i],pole[i]); Rt=R["torso"][i]; d1,d2=e_-sh,w_-e_; r1=un(J['el_'+s]-J['sh_'+s]); RA=least(r1,un(d1)); RF=least(RA@un(J['wr_'+s]-J['el_'+s]),un(d2))@RA
            rel=Ro.from_matrix(HR[i]@RF.T); ax=un(d2); q=rel.as_quat(); tws.append(2*math.atan2(q[:3]@ax,q[3])); keep.append((Rt,RA,RF,ax))
        tws=np.unwrap(np.array(tws)); tws-=2*math.pi*np.round(np.median(tws)/(2*math.pi)); tws=sm(np.clip(tws,-2.6,2.6),5)
        for i in range(N):
            Rt,RA,RF,ax=keep[i]; RF=Ro.from_rotvec(ax*tws[i]*.62).as_matrix()@RF
            R["arm_"+s][i],R["fore_"+s][i],R["hand_"+s][i]=Rt@RA,Rt@RF,Rt@HR[i]
        for k in("arm_","fore_","hand_"): R[k+s]=smR(R[k+s],3)
        for i in range(N): X["arm_"+s][i]=X["torso"][i]+R["torso"][i]@(SH-J["pelvis"]); X["fore_"+s][i]=X["arm_"+s][i]+R["arm_"+s][i]@(J["el_"+s]-J["sh_"+s]); X["hand_"+s][i]=X["fore_"+s][i]+R["fore_"+s][i]@(J["wr_"+s]-J["el_"+s])
    # ------- fingers: every one a little later than the one before, never quite still
    FG=np.zeros((N,2,5,4)); rng=np.random.default_rng(4)
    for h,s in enumerate("lr"):
        ks=score["fingers"][s]
        for f in range(5):
            dl=(.03,0,.03,.06,.09)[f]; goal=np.array([fingers.P([p for q,p in ks if q<=max(x-dl,ks[0][0])][-1])[f] for x in t]); FG[:,h,f]=spring(goal,om=(12,13,12.5,12,11)[f]); 
            for j in range(3): FG[:,h,f,j]+=1.6*np.sin(t*(.9+.13*f+.2*h)+f*1.1+j*.4+h*2)+.9*np.sin(t*(2.1+.17*f)+f*2+h)
    print("arms lifted by",lift); names=list(R); np.savez("mo.npz",names=np.array(names),R=np.stack([R[k] for k in names],1),X=np.stack([X[k] for k in names],1),toe=np.stack([B["F"][s]["toe"] for s in "lr"],1),fingers=FG,ball=BALL,moving=1-w,way=sm(B['P'][:,:2]-np.array([0,-.053]),25)); return R,X
SCORE={"r":[(2.75,3.75,9.2,10.3,"fold_r")],"l":[(2.70,3.68,8.05,8.6,"fold_l"),(8.10,9.05,99,100,"heart")],"fingers":{"r":[(0,"relaxed"),(3.0,"fold"),(4.6,"folded"),(5.5,"fold"),(6.6,"folded"),(9.4,"relaxed")],"l":[(0,"relaxed"),(3.0,"fold"),(4.7,"folded"),(5.6,"fold"),(8.15,"chest"),(10.25,"clutch")]}}
if __name__=="__main__":
    TAKE=sys.argv[1] if len(sys.argv)>1 else "."; perf=json.load(open(TAKE+("/perf.json" if TAKE!="." else "/perf_hero.json"))); sk=int(perf.get("skip",0))          # who already stands when the scene begins: her way in is left out
    if sk: perf["tracks"]={k:[v[0]]*sk+list(v) for k,v in perf["tracks"].items()}
    sc=json.load(open(TAKE+"/score.json")) if TAKE!="." else SCORE; f=sk/FPS
    if TAKE!=".": sc={**{s:[(a+f,b+f,c+f,d+f,n) for a,b,c,d,n in sc[s]] for s in "lr"},"fingers":{s:[((t+f) if j else 0,p) for j,(t,p) in enumerate(sc["fingers"][s])] for s in "lr"}}
    B=build(perf); R,X=compose(perf,sc,B)
    if TAKE!=".":
        Q=dict(np.load("mo.npz")); 
        for k in("R","X","toe","fingers","moving","way"): Q[k]=Q[k][sk:]
        np.savez(TAKE+"/mo.npz",**Q)
    v={k:np.linalg.norm(np.diff(X[k],axis=0),axis=1).max()*FPS for k in("hand_l","hand_r","foot_l","foot_r","head")}; print("top speeds m/s",{k:round(float(x),2) for k,x in v.items()})
