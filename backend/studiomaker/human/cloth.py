"""The skirt as cloth: a cage of angle x height with weight, swing, wind and legs that push it. The fine mesh takes over how far each place of the cage is from where the bones alone would put it.
python cloth.py -> skirt.npz (displacement of the cage for every frame, in her own frame of the hips turned to the room)"""
import numpy as np,math
CT,CZ=56,44; S_=lambda x: np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
def spread(g,times):
    for _ in range(times): u=np.concatenate([g[:,:1],g[:,:-1]],1); d=np.concatenate([g[:,1:],g[:,-1:]],1); g=.3*g+.7*(np.roll(g,1,0)+np.roll(g,-1,0)+u+d)/4
    return g
class Skirt:
    def __init__(s,HB,UF,JP,WB):
        B0=HB["bv"].astype(float)*UF; s.ids=np.flatnonzero(HB["cloth"]>.35); sv=B0[s.ids]; sc=np.clip((HB["cloth"][s.ids].astype(float)-.35)/.35,0,1); tp=np.clip(((JP["hip_l"][2]+.045*UF)-sv[:,2])/(.075*UF),0,1); s.sc=(sc*S_(tp))[:,None]; dc=sv[:,:2]-JP["pelvis"][:2]; ct=(np.arctan2(dc[:,0],-dc[:,1])/(2*np.pi)+.5)*CT; s.zl,s.zh=sv[:,2].min(),sv[:,2].max(); cz=(sv[:,2]-s.zl)/(s.zh-s.zl)*(CZ-1.001); i0=np.floor(ct).astype(int); k0=np.clip(np.floor(cz).astype(int),0,CZ-2); f,g=ct-i0,cz-k0
        s.CI=np.stack([(i0%CT)*CZ+k0,((i0+1)%CT)*CZ+k0,(i0%CT)*CZ+k0+1,((i0+1)%CT)*CZ+k0+1],1); s.CW=np.stack([(1-f)*(1-g),f*(1-g),(1-f)*g,f*g],1); num=np.zeros((CT*CZ,WB.shape[1])); den=np.zeros(CT*CZ)
        for k in range(4): np.add.at(num,s.CI[:,k],WB[s.ids]*(s.CW[:,k:k+1]*s.sc)); np.add.at(den,s.CI[:,k],s.CW[:,k]*s.sc[:,0])
        cage=spread(num.reshape(CT,CZ,-1),6)/np.maximum(spread(den.reshape(CT,CZ,1),6),1e-9); s.cage=cage.reshape(CT*CZ,-1); s.cage/=np.maximum(s.cage.sum(1,keepdims=True),1e-9); w=sum(s.cage[s.CI[:,k]]*s.CW[:,k:k+1] for k in range(4)); w/=np.maximum(w.sum(1,keepdims=True),1e-9); s.w=WB[s.ids]*(1-s.sc)+w*s.sc
        out=HB["outer"][s.ids]>.5; r=np.hypot(dc[:,0],dc[:,1]); n=np.round(ct).astype(int)%CT*CZ+np.round(cz).astype(int); m=np.zeros(CT*CZ); np.maximum.at(m,n,np.where(out&(s.sc[:,0]>.3),r,0)); has=(m>0).astype(float).reshape(CT,CZ,1); R=m.reshape(CT,CZ,1); s.has=has[...,0]>0
        filled=spread(R,8)/np.maximum(spread(has,8),1e-6); R=np.where(has>0,R,filled); R=np.where(R>0,R,.15); R=spread(R,1)[...,0]; th=(np.arange(CT)/CT-.5)*2*np.pi; z=s.zl+(s.zh-s.zl)*np.arange(CZ)/(CZ-1); s.rest=np.stack([JP["pelvis"][0]+R*np.sin(th)[:,None],JP["pelvis"][1]-R*np.cos(th)[:,None],np.broadcast_to(z,(CT,CZ))],-1); s.z=z; s.top=JP["hip_l"][2]; s.er=np.stack([np.sin(th),-np.cos(th),0*th],1)
    def add(s,x,disp): return x+sum(disp[s.CI[:,k]]*s.CW[:,k:k+1] for k in range(4))*s.sc
def simulate(sk,R,X,names,rest,fps=24,sub=6,wind=.8,seed=3):
    """R, X: rotations and places of all parts per frame; names in the order of the weights: list of (weight column, part index)"""
    n=len(R); P0=sk.rest.reshape(-1,3); goal=np.zeros((n,CT*CZ,3)); er=np.zeros((n,CT*CZ,3)); E0=np.repeat(sk.er,CZ,0)
    for i in range(n):
        for c,p in names: 
            w=sk.cage[:,c:c+1]
            if w.max()>1e-4: goal[i]+=((P0-rest[p])@R[i,p].T+X[i,p])*w
        er[i]=E0@R[i,0].T
    pin=S_((np.broadcast_to(sk.z,(CT,CZ))-(sk.top-.135))/.12).reshape(-1); h=np.clip((sk.top-.02-np.broadcast_to(sk.z,(CT,CZ)))/.45,0,1).reshape(-1); om=11*(1-h)**1.5+3.4; ze=.30; idx=np.arange(CT*CZ).reshape(CT,CZ); L=[]
    a,b=idx[:,:-1].ravel(),idx[:,1:].ravel(); L.append((a,b,np.full(len(a),1.),True)); a,b=idx.ravel(),np.roll(idx,-1,0).ravel(); col=np.repeat(np.arange(CT),CZ); cut=np.ones(len(a)); low=(np.tile(sk.z,CT)<sk.top-.10); import who; slit=who.WHO.get('skirt')!='closed'
    if slit: cut[low&np.isin(col,(39,40))]=0; cut[low&(col>=16)&(col<=23)]=.04
    L.append((a,b,cut*.9,False)); a,b=idx[:,:-2].ravel(),idx[:,2:].ravel(); L.append((a,b,np.full(len(a),.6),True))
    for st in(5,9): a,b=idx[:,:-st].ravel(),idx[:,st:].ravel(); L.append((a,b,np.full(len(a),.55),True))
    a,b=idx.ravel(),np.roll(idx,-3,0).ravel(); k3=np.full(len(a),.35); k3[slit&low&(((col>=37)&(col<=40))|((col>=14)&(col<=23)))]=0; L.append((a,b,k3,True)); L=[(a,b,k,np.linalg.norm(P0[a]-P0[b],axis=1),both) for a,b,k,both in L]
    dt=1/fps/sub; x=goal[0].copy(); v=np.zeros_like(x); rg=np.random.default_rng(seed); ph=rg.uniform(0,6.3,4); out=np.zeros((n,CT*CZ,3)); vis=np.array([0,0,0.]); th=np.repeat((np.arange(CT)/CT-.5)*2*np.pi,CZ); zz=np.tile(sk.z,CT); lg=[names_ for names_ in ("leg_","shin_","foot_")]; NM=sk.NM
    for i in range(-30,n):
        i1=max(i,0); i0=max(i-1,0); vel=(X[min(12,n-1),0]-X[0,0])/12*fps if i<=0 else None
        for q in range(sub):
            f=(q+1)/sub; g=goal[i0]*(1-f)+goal[i1]*f; e=er[i1]; t=(i+f)/fps; c0,c1=[{k:X[j,NM.index(k)] for k in("leg_l","shin_l","foot_l","leg_r","shin_r","foot_r")} for j in(i0,i1)]
            gust=wind*np.stack([.55*np.sin(t*1.35+ph[0]+zz*1.2)+.26*np.sin(t*2.9+ph[1]+th*2+zz*1.5),.30*np.sin(t*1.05+ph[2])+.22*np.sin(t*2.4+ph[3]+th*3+zz*1.6)+.18,0*zz],1); air=gust-(vel if vel is not None else 0)
            nrm=np.abs((air*e).sum(1,keepdims=True))/(np.linalg.norm(air,axis=1,keepdims=True)+1e-6)
            acc=(g-x)*(om**2)[:,None]-v*(2*ze*om)[:,None]+(air-v)*(.7+1.3*nrm)*h[:,None]*1.6; v=v+acc*dt; y=x+v*dt; y=y*(1-pin[:,None])+g*pin[:,None]
            for it in range(5):
                for a,b,k,l0,both in L:
                    d=y[b]-y[a]; l=np.linalg.norm(d,axis=1)+1e-9; c=(l-l0)/l*.5*k; c=np.where((l<l0)&~both,c*.12,c); dd=d*c[:,None]; wa,wb=(1-pin[a])[:,None],(1-pin[b])[:,None]; cor=np.zeros_like(y); cnt=np.zeros(len(y)); np.add.at(cor,a,dd*wa); np.add.at(cor,b,-dd*wb); y=y+cor*.62
                for s in "lr":
                    for p0n,p1n,rc in(("leg_"+s,"shin_"+s,.088),("shin_"+s,"foot_"+s,.080)):
                        p0,p1=c0[p0n]*(1-f)+c1[p0n]*f,c0[p1n]*(1-f)+c1[p1n]*f; d=p1-p0; Ln=np.linalg.norm(d); d=d/Ln; s_=(y-p0)@d; o=y-p0-np.clip(s_,0,Ln)[:,None]*d; r_=np.interp(s_,*sk.girth[p0n])+.013; ep=e-(e@d)[:,None]*d; ee=np.maximum((ep*ep).sum(1),.2); oe=(o*ep).sum(1); oo=(o*o).sum(1); hit=(oo<r_*r_)&(s_>0)&(s_<Ln+.03); tt=(-oe+np.sqrt(np.maximum(oe*oe-ee*(oo-r_*r_),0)))/ee; y=y+e*(np.where(hit,np.minimum(tt,.12),0)*(1-pin)*.8)[:,None]
            y[:,2]=np.maximum(y[:,2],.03); v=(y-x)/dt*.995; sp=np.linalg.norm(v,axis=1,keepdims=True); v=v*np.minimum(1,4./np.maximum(sp,1e-6)); x=y
        if i>=0: out[i]=x-goal[i]
    k=np.array([.22,.56,.22]); out=np.stack([out[np.clip(np.arange(n)+d,0,n-1)] for d in(-1,0,1)],0); out=(out*k[:,None,None,None]).sum(0); sm=out.reshape(n,CT,CZ,3); kz9=np.hanning(9)[1:-1]; kz9/=kz9.sum(); sm=np.apply_along_axis(lambda a: np.convolve(np.pad(a,3,'edge'),kz9,'valid'),2,sm); sm=np.stack([spread(q,1) for q in sm]); return sm.reshape(n,CT*CZ,3)
def girth(H,J,UF):
    """How thick each leg is in its trousers along thigh and shin (95 % of what is there)."""
    import who
    if who.WHO.get('skirt')=='closed': k=UF/1.88; g=np.linspace(0,.5,13); return {**{'leg_'+s:(g,np.interp(g,[0,.2,.42],[.082,.080,.068])*k) for s in 'lr'},**{'shin_'+s:(g,np.interp(g,[0,.15,.4],[.066,.064,.050])*k) for s in 'lr'}}
    v=H["bv"].astype(float)*UF; tr=H["trous"]>.5; out={}; w=H["bw"]; nm=[str(x) for x in H["names"]]
    for s in "lr":
        side=w[:,[nm.index(k+s) for k in("leg_","shin_")]].sum(1)>.5
        for a,b,n in(("hip","kn","leg_"),("kn","an","shin_")):
            p0,p1=J[a+"_"+s],J[b+"_"+s]; d=p1-p0; L=np.linalg.norm(d); d/=L; t=(v-p0)@d; r=np.linalg.norm(v-p0-t[:,None]*d,axis=1); k=tr&side&(t>0)&(t<L); g=np.linspace(0,L,13); m=np.array([np.percentile(r[k&(np.abs(t-x)<.03)],97) if (k&(np.abs(t-x)<.03)).sum()>30 else np.nan for x in g]); ok=~np.isnan(m); out[n+s]=(g,np.interp(g,g[ok],m[ok]) if ok.any() else np.full(13,.07))
    return out
def load(U=__import__("who").UF):
    H=np.load("out/hero.npz"); J={str(k):x*U for k,x in zip(H["jnames"],H["joints"])}; nm=[str(x) for x in H["names"]]; sk=Skirt(H,U,J,H["bw"].astype(float)); return H,J,nm,sk
if __name__=="__main__":
    H,J,nm,sk=load(); import sys; TAKE=sys.argv[1]+"/" if len(sys.argv)>1 else ""; Q=np.load(TAKE+"mo.npz"); names=[str(x) for x in Q["names"]]; rest={"pelvis":J["pelvis"],"torso":J["pelvis"],"head":J["neck"],**{a+"_"+s:J[b+"_"+s] for s in "lr" for a,b in(("arm","sh"),("fore","el"),("hand","wr"),("leg","hip"),("shin","kn"),("foot","an"))}}; sk.NM=names; sk.girth=girth(H,J,__import__("who").UF); print({k:np.round(v[1],3).tolist() for k,v in sk.girth.items()}); d=simulate(sk,Q["R"],Q["X"],[(nm.index(k),names.index(k)) for k in nm],[rest[k] for k in names]); np.savez(TAKE+"skirt.npz",d=d.astype(np.float32)); a=np.linalg.norm(d,axis=2); print("cloth away from the bones, cm: mean",(a[:80].mean()*100).round(1),"max",(a.max()*100).round(1),"while standing",(a[110:].mean()*100).round(1),"step per frame max",(np.linalg.norm(np.diff(d,axis=0),axis=2).max()*100).round(1))
