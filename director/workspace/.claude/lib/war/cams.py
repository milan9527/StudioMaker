"""cams.py : cameras and states of the shots, numpy only (sky job here, Blender there). cam(S,t)-> 4x4 camera to world, lens, focus point"""
import numpy as np,math
S_=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); un=lambda v:v/max(np.linalg.norm(v),1e-12)
def key(K,t,ease=True):
    """K: [[t,[..]],..] or one value"""
    if not hasattr(K,"__len__") or not hasattr(K[0],"__len__"): return np.asarray(K,float)
    T=[k[0] for k in K]; V=np.array([np.atleast_1d(np.asarray(k[1],float)) for k in K]); 
    if t<=T[0]: return V[0]
    if t>=T[-1]: return V[-1]
    i=int(np.searchsorted(T,t,"right"))-1; u=(t-T[i])/(T[i+1]-T[i]); 
    if len(T)==2: u=S_(u) if ease else u; return V[0]*(1-u)+V[1]*u
    h=np.diff(T); sc=(V[1:]-V[:-1])/h[:,None]          # keeps its shape: never beyond the keys (light would become negative)
    def slope(k):
        if k==0: return sc[0]*.5
        if k==len(T)-1: return sc[-1]*.5
        a,b=sc[k-1],sc[k]; w1,w2=2*h[k]+h[k-1],h[k]+2*h[k-1]; ok=a*b>0; return np.where(ok,(w1+w2)/(w1/np.where(ok,a,1)+w2/np.where(ok,b,1)),0.)
    d0,d1=slope(i),slope(i+1); H=h[i]; return V[i]*(1+2*u)*(1-u)**2+d0*H*u*(1-u)**2+V[i+1]*u*u*(3-2*u)+d1*H*u*u*(u-1)
def cam(C,t):
    f=key(C["from"],t); a=key(C["to"],t); h=C.get("hand",.3); sd=C.get("seed",0); w=lambda k,s:math.sin(t*s+k*1.7+sd)*.6+math.sin(t*s*2.3+k*4.1+sd)*.3; d=np.linalg.norm(a-f); f=f+np.array([w(1,1.1),w(2,.9),w(3,1.3)])*.006*h*min(d,6)**.5; a=a+np.array([w(4,1.3),w(5,1.1),w(6,1.5)])*.0035*h*d**.9
    if "shake" in C: q=float(key(C["shake"],t)[0]); a=a+np.array([math.sin(t*61+sd),0,math.sin(t*73+1+sd)])*q*d*.01
    z=un(f-a); x=un(np.cross([0,0,1.],z)); y=np.cross(z,x); r=math.radians(float(np.ravel(key(C.get("roll",0.),t))[0])); x,y=x*math.cos(r)+y*math.sin(r),y*math.cos(r)-x*math.sin(r); M=np.eye(4); M[:3,0],M[:3,1],M[:3,2],M[:3,3]=x,y,z,f; return M,float(np.ravel(key(C["lens"],t))[0]),a
def skyjob(S,frames,res,steps=110,enveach=1000,fps=24):
    """arrays for sky.py"""
    M=[];T=[];st={}; sky=S["st"]["sky"]; keys=list(sky); 
    for i in frames:
        t=i/fps; m,l,_=cam(S["cam"],t); M.append(m); T.append((18./l,18./l*res[1]/res[0]))
        for k in keys: K=sky[k]; v=(K(t) if callable(K) else key(K,t)); st.setdefault(k,[]).append(np.ravel(v) if np.size(v)>1 else float(np.ravel(v)[0]))
    st={k:np.array(v) for k,v in st.items()}; st.setdefault("t",np.array(frames)/fps+S.get("skyt",3.)); return dict(cam=np.array(M,np.float32),tan=np.array(T),res=np.array(res),idx=np.array(frames),st=st,enveach=enveach,steps=steps)
