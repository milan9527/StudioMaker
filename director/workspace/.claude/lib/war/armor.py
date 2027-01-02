"""armor.py : lamellar armour (zha jia) plate by plate: cuirass front and back, yoke and straps, upper-arm guards, skirt of plates that rides on the simulated robe -> b/armor.npz
rest = level arms, metres.  who.json armor: {w,h: plate size, gold: 0..1, mat:'iron'|'lacquer'}"""
import sys,json,numpy as np; sys.path.insert(0,"."); import rig; from scipy.spatial import cKDTree; from scipy import ndimage as nd
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); un=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12); WHO=json.load(open("who.json")); AR=WHO.get("armor"); rng=np.random.default_rng(3)
if not AR: print("no armour"); sys.exit()
R=rig.Rig(); z=R.z; G=R.tpose(); BW=z["cw"].astype(float); B=rig.skin(z["cv"].astype(float),BW,G[0]); D=np.load("b/dress.npz"); ZW,YC,ZA=[float(D[k]) for k in("ZW","YC","ZA")]; I=R.I; nb=len(R.bones); kd=cKDTree(B); PW,PH=AR.get("w",.026),AR.get("h",.050)
def wt(P,k=40,s=.03): d,i=kd.query(P,k=k); w=1/(d+s)**2; w/=w.sum(1,keepdims=True); return (BW[i]*w[...,None]).sum(1)
def plate(w,h,t=.0016,bow=.0022,nx=5,ny=6):
    """one plate: x across, y up, z outwards; top corners round, sides bevelled, a little bowed"""
    u=np.linspace(-1,1,nx); v=np.linspace(-1,1,ny); U,V=np.meshgrid(u,v,indexing="ij"); sq=np.where(V>.3,1-.22*np.clip((V-.3)/.7,0,1)**3,1-.06*np.clip((-V-.6)/.4,0,1)**2); X=U*w/2*sq; Y=V*h/2; Z=bow*(1-U**2); e=np.maximum(np.abs(U),np.abs(V)); top=np.stack([X*(1-.05*(e>.99)),Y*(1-.02*(e>.99)),Z+t*np.where(e>.99,.35,1.)],-1).reshape(-1,3); bot=np.stack([X,Y,Z-t*.5],-1).reshape(-1,3); k=np.arange(nx*ny).reshape(nx,ny); q=np.stack([k[:-1,:-1],k[1:,:-1],k[1:,1:],k[:-1,1:]],-1).reshape(-1,4); r=np.r_[k[:,0],k[-1,1:],k[-2::-1,-1],k[0,-2:0:-1]]; r2=np.roll(r,-1); return np.concatenate([top,bot]),np.concatenate([q,np.stack([r,r+nx*ny,r2+nx*ny,r2],1)]),np.concatenate([e.ravel(),0*e.ravel()])
def stitch(x,y0,y1,z0,r=.0010,n=7):          # a leather thong that shows on the plate
    t=np.linspace(0,1,n); L=np.stack([0*t+x,y0+(y1-y0)*t,z0+.0016*np.sin(np.pi*t)],1); f=np.arange(6)/6*2*np.pi; V=(L[:,None]+np.stack([np.cos(f)*r*1.5,0*f,np.sin(f)*r],1)[None]).reshape(-1,3); k=np.arange(n*6).reshape(n,6); j=np.roll(k,-1,1); return V,np.stack([k[:-1],j[:-1],j[1:],k[1:]],-1).reshape(-1,4)
PV,PF,PE=plate(PW,PH); SV,SF=[],[]; o=0
for x in(-.26*PW,.26*PW):
    for y0,y1 in((.10*PH,.30*PH),(-.36*PH,-.22*PH)): a,b=stitch(x,y0,y1,.0030); SV.append(a); SF.append(b+o); o+=len(a)
for s in(-1,1): a,b=stitch(0,-.05*PH,.05*PH,.0034); a=a[:,[1,0,2]]; a[:,1]+=s*.02*PH+.38*PH; SV.append(a); SF.append(b+o); o+=len(a)
SV,SF=np.concatenate(SV),np.concatenate(SF)
C,Fr,WT,KIND=[],[],[],[]          # centre, frame (x across,y up,z out), weights, kind
SK=dict(th=[],z=[])
def put(c,x,y,n,w,kind): C.append(c); Fr.append(np.stack([x,y,n],-1)); WT.append(w); KIND.append(np.full(len(c),kind))
# ---- the trunk, a taut form outside robe and body
tor=(np.abs(B[:,0])<.235)&(B[:,2]>.94)&(B[:,2]<1.56); zz=np.arange(.98,1.50,.02); pr=[]
for q in zz: m=tor&(np.abs(B[:,2]-q)<.016)&(np.abs(B[:,0])<.20); p=B[m]; pr.append((np.abs(p[:,0]).max(),p[:,1].min(),p[:,1].max()))
pr=nd.gaussian_filter1d(np.array(pr),2.,axis=0); pr[:,0]=np.minimum(pr[:,0],.185)
def form(th,zc,air):
    rx=np.interp(zc,zz,pr[:,0])+air; yf,yb=np.interp(zc,zz,pr[:,1])-air,np.interp(zc,zz,pr[:,2])+air; yf=np.minimum(yf,np.interp(zc,[1.05,1.2,1.34,1.46],[yf.min() if np.ndim(yf) else yf]*4)+.03); ry,yc=(yb-yf)/2,(yb+yf)/2; p=2.5; s,c=np.sin(th),np.cos(th); k=(np.abs(s/rx)**p+np.abs(c/ry)**p)**(-1/p); return np.stack([s*k,yc-c*k,zc+0*th],-1)
def rows(z0,z1,air,keep,wf,kind,rise=.62):
    nr=int(round((z1-z0)/(PH*rise)))+1
    for i,zc in enumerate(np.linspace(z0,z1,nr)):
        t=np.linspace(0,2*np.pi,721); L=form(t,np.full(721,zc),air); s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(L,axis=0),axis=1))]; n=int(round(s[-1]/(PW*.80))); th=np.interp((np.arange(n)+.5*(i%2)+.0)/n*s[-1],s,t); a=air+.0035*((nr-i)/nr)          # lower rows lie outside (upper rows tuck under for the skirt, outside for the trunk)
        P=form(th,np.full(n,zc),air); e=.004; dx=un(form(th+e,np.full(n,zc),air)-form(th-e,np.full(n,zc),air)); up=un(form(th,np.full(n,zc+.01),air)-form(th,np.full(n,zc-.01),air)); nn=un(np.cross(dx,up)); nn*=np.sign((nn*(P-[0,YC,0])*[1,1,0]).sum(1,keepdims=True)); up=np.cross(nn,dx); tilt=np.radians(5.); u2=up*np.cos(tilt)+nn*np.sin(tilt)*(1 if kind<2 else -1); n2=np.cross(dx,u2); k=keep(P,th); sh=np.radians(4.); dx2=dx*np.cos(sh)+n2*np.sin(sh); n3=np.cross(dx2,u2); put(P[k],dx2[k],u2[k],n3[k],wf(P[k],th[k]),kind)
aX=lambda P:np.abs(P[:,0])
neckf=lambda P:np.where(P[:,1]<YC+.02,np.interp(aX(P),[0,.045,.075,.11,.2],[1.325,1.345,1.40,1.46,1.5]),1.43)          # the low neck in front, high at the back
def keepT(P,th): arm=(aX(P)>np.interp(P[:,2],[1.20,1.26,1.32,1.42],[.30,.20,.150,.135])); return ~arm&(P[:,2]+PH*.4<neckf(P))
def wT(P,th): w=wt(P*[.8,1,1]); A=[i for i,b in enumerate(R.bones) if b.startswith(("upperarm","lowerarm","wrist","finger","metac"))]; w[:,A]=0; w/=w.sum(1,keepdims=True); return w
rows(1.085,1.405,.036,keepT,wT,0)
# ---- guards of the upper arms: half a tube over the shoulder, open below
for S,sg in((".L",1.),(".R",-1.)):
    a=R.P[0,I("upperarm01"+S)]; b=R.P[0,I("lowerarm01"+S)]; L_=abs(b[0]-a[0]); nr=8
    for i in range(nr):
        u=i/(nr-1); x=abs(a[0])-.046+u*(L_*.80+.026); r=np.interp(u,[0,.2,.45,1],[.074,.090,.096,.084]); cz=ZA+.004; th=np.arange(-118,119,np.degrees(PW*.80/r)); th=np.radians(th+(.5*np.degrees(PW*.8/r) if i%2 else 0)); th=th[np.abs(th)<np.radians(125)]; n=len(th); nn=np.stack([0*th,np.sin(th),np.cos(th)],1); P=np.stack([0*th+sg*x,a[1]+np.sin(th)*r,cz+np.cos(th)*r],1); up=np.tile([-sg,0,0.],(n,1)); t_=np.radians(6.); u2=up*np.cos(t_)-nn*np.sin(t_)*1.; dx=np.cross(u2,np.cross(up,u2)*0+np.cross(up,nn)*0+nn) ; dx=un(np.cross(up,nn)); n2=np.cross(dx,u2); n2*=np.sign((n2*nn).sum(1,keepdims=True)); W=np.zeros((n,nb)); s=S_(u/.5); W[:,I("upperarm01"+S)]=.12+.88*s; W[:,I("clavicle"+S)]=(1-.12-.88*s); put(P,dx,u2,n2,W,1)
# ---- skirt of plates: bound to the robe later (angle round the body, height)
n0=sum(len(c) for c in C)
def skirt(zc): return np.interp(zc,[.55,.80,.95,1.05,1.12],[.300,.262,.232,.205,.188])
zs=np.arange(ZW-.085,AR.get("low",.66),-PH*.62)
for i,zc in enumerate(zs):
    rx,ry=skirt(zc)+.014,skirt(zc)*.86+.014; t=np.linspace(0,2*np.pi,721); f=lambda t:np.stack([np.sin(t)*rx,YC+.01-np.cos(t)*ry,0*t+zc],-1); L=f(t); s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(L,axis=0),axis=1))]; n=int(round(s[-1]/(PW*.80))); th=np.interp((np.arange(n)+.5*(i%2))/n*s[-1],s,t); gap=np.minimum.reduce([np.abs((th-g+np.pi)%(2*np.pi)-np.pi)*rx for g in(0.,np.pi*.5,np.pi,np.pi*1.5)]); k=gap>np.interp(zc,[.6,1.05],[.018,.007]); th=th[k]; P=f(th); nn=un(np.stack([np.sin(th)*ry,-np.cos(th)*rx,0*th+.0],1)); dx=np.stack([np.cos(th),np.sin(th),0*th],1); dx=un(dx-nn*(dx*nn).sum(1,keepdims=True)); up=np.cross(nn,dx); up*=np.sign(up[:,2:3]); put(P,dx,up,nn,np.zeros((len(th),nb)),2); SK["th"].append(th); SK["z"].append(0*th+zc)
# ---- leather under the plates on the shoulders: front edge, over the shoulder, to the back blade; two straps with buckles
YK=[]
def yoke(sg,x0,x1,air,ph0=-112,ph1=96,nx=12,nph=44):
    f4=z["cf"]; xs=np.linspace(x0,x1,nx)*sg; ph=np.radians(np.linspace(ph0,ph1,nph)); O_=np.array([0,YC+.055,1.335]); P=np.zeros((nx,nph,3)); sel=(B[:,2]>1.15)&(B[:,2]<1.60)
    for i,x in enumerate(xs):
        q=B[sel&(np.abs(B[:,0]-x)<.014)]; an=np.arctan2(q[:,1]-O_[1],q[:,2]-O_[2]); r=np.hypot(q[:,1]-O_[1],q[:,2]-O_[2]); rr=[np.percentile(r[np.abs(an-a)<.13],85) if (np.abs(an-a)<.13).any() else np.nan for a in ph]; rr=np.array(rr); rr=np.interp(ph,ph[np.isfinite(rr)],rr[np.isfinite(rr)]); P[i,:,0]=x; P[i,:,1]=rr
    P[:,:,1]=nd.gaussian_filter(P[:,:,1],(1.6,2.2),mode="nearest")+air; r=P[:,:,1].copy(); P[:,:,1]=O_[1]+np.sin(ph)*r; P[:,:,2]=O_[2]+np.cos(ph)*r; return P
for sg in(1,-1):
    for nm,x0,x1,a,t,p0,p1 in(("yoke",.080,.205,.031,.0035,-104,92),("strap",.118,.150,.0375,.003,-118,104)):
        P=yoke(sg,x0,x1,a,p0,p1); N=un(np.cross(np.gradient(P,axis=0),np.gradient(P,axis=1))); N*=np.sign((N*(P-[0,YC+.05,1.33])).sum(-1,keepdims=True)); m=P.shape; V=np.concatenate([(P+N*t).reshape(-1,3),(P-N*.001).reshape(-1,3)]); k_=np.arange(m[0]*m[1]).reshape(m[:2]); q=np.stack([k_[:-1,:-1],k_[1:,:-1],k_[1:,1:],k_[:-1,1:]],-1).reshape(-1,4); r_=np.r_[k_[:,0],k_[-1,1:],k_[-2::-1,-1],k_[0,-2:0:-1]]; r2=np.roll(r_,-1); w=wT(V,None); YK.append((V,np.concatenate([q,q[:,::-1]+m[0]*m[1],np.stack([r_,r_+m[0]*m[1],r2+m[0]*m[1],r2],1)]),w,nm))
# ---- a broad leather belt over the seam of trunk and skirt, with a buckle
th=np.linspace(0,2*np.pi,160,endpoint=False); hz_=np.linspace(-.021,.021,7); X=np.stack([form(th,np.full(160,ZW-.056+h),.0505) for h in hz_],1); N_=un(np.stack([np.sin(th),-np.cos(th),0*th],1))[:,None].repeat(7,1); X=X+N_*(.0022*(1-(np.abs(hz_)/.021)**4))[None,:,None]; kk=np.arange(160*7).reshape(160,7); j_=np.roll(kk,-1,0); q=np.stack([kk[:,:-1],j_[:,:-1],j_[:,1:],kk[:,1:]],-1).reshape(-1,4); V=np.concatenate([(X+N_*.002).reshape(-1,3),(X-N_*.002).reshape(-1,3)]); rim=[np.stack([kk[:,c],j_[:,c],j_[:,c]+1120,kk[:,c]+1120],1) for c in(0,6)]
WQ=np.zeros((len(V),nb)); WQ[:,I("spine04")]=.6; WQ[:,I("spine03")]=.4; YK.append((V,np.concatenate([q,q[:,::-1]+1120]+rim),WQ,"belt2")); cb=X[0,3]+np.array([0,-.006,0]); u_=np.linspace(0,2*np.pi,56,endpoint=False); ro=np.stack([np.sign(np.cos(u_))*np.abs(np.cos(u_))**.45*.027,0*u_,np.sign(np.sin(u_))*np.abs(np.sin(u_))**.45*.024],1); pr_=[(.62,0.),(.66,.004),(.82,.0055),(.97,.004),(1.,0.),(.97,-.003),(.66,-.003)]; V=np.concatenate([cb+ro*s*[1,1,1]+[0,-d,0] for s,d in pr_]); m_=len(pr_); kk=np.arange(m_*56).reshape(m_,56); jj=np.roll(kk,-1,1); ii=np.roll(kk,-1,0); iijj=np.roll(ii,-1,1); WQ=np.zeros((len(V),nb)); WQ[:,I("spine04")]=.6; WQ[:,I("spine03")]=.4; YK.append((V,np.stack([kk,jj,iijj,ii],-1).reshape(-1,4),WQ,"gilt"))
C,Fr,WT,KIND=[np.concatenate(x) for x in(C,Fr,WT,KIND)]; det=np.linalg.det(Fr); Fr[det<0,:,0]*=-1
O=dict(C=C.astype(np.float32),Fr=Fr.astype(np.float32),W=WT.astype(np.float32),kind=KIND,PV=PV.astype(np.float32),PF=PF,PE=PE.astype(np.float32),SV=SV.astype(np.float32),SF=SF,th=np.concatenate(SK["th"]).astype(np.float32),z=np.concatenate(SK["z"]).astype(np.float32),bones=R.bones); [O.update({f"yk{i}|V":v.astype(np.float32),f"yk{i}|F":f,f"yk{i}|W":w.astype(np.float32),f"yk{i}|n":n_}) for i,(v,f,w,n_) in enumerate(YK)]; O["nyk"]=len(YK); np.savez("b/armor.npz",**O); print("plates",len(C),[(KIND==k).sum() for k in(0,1,2)],"points",len(C)*(len(PV)+len(SV)))
if __name__=="__main__":
    from cvw import view; from PIL import Image
    f4=z["cf"]; M=[(B,np.concatenate([f4[:,[0,1,2]],f4[:,[0,2,3]]]),(.95,.75,.65))]; X=C[:,None]+np.einsum("nij,kj->nki",Fr,PV); n=len(PV); F=np.concatenate([PF[:,[0,1,2]],PF[:,[0,2,3]]]); M.append((X.reshape(-1,3),(F[None]+np.arange(len(C))[:,None,None]*n).reshape(-1,3),(.55,.58,.62)))
    [M.append((v,np.concatenate([f[:,[0,1,2]],f[:,[0,2,3]]]),(.45,.28,.18))) for v,f,_,_ in YK]
    im=Image.new("RGB",(990,560)); [im.paste(view(M,np.radians(a),330,560,560,np.array([0,-.05]),1.08),(330*i,0)) for i,a in enumerate((0,60,180))]; im.save("d/armor.jpg",quality=86)
