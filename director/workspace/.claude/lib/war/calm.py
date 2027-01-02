"""calm.py who/take[:sigma] .. : flutter quicker than a cloth can move is taken out of the simulated robe and hair, seen from the body (walks are not blurred); the untouched simulation stays in simo/raw"""
import sys,os,shutil,numpy as np
def gf(x,s): r=int(3*s)+1; k=np.exp(-.5*(np.arange(-r,r+1)/s)**2); k/=k.sum(); y=np.concatenate([np.repeat(x[:1],r,0),x,np.repeat(x[-1:],r,0)]); return sum(k[i]*y[i:i+len(x)] for i in range(2*r+1))
for a in sys.argv[1:]:
    a,_,s=a.partition(":"); s=float(s or 1.4); w,t=a.split("/"); d=f"who/{w}/simo/"; os.makedirs(d+"raw",exist_ok=True); f=d+t+".npz"; r=d+"raw/"+t+".npz"
    if not os.path.exists(r) or os.path.getmtime(f)>os.path.getmtime(r)+1 and not os.path.exists(f+".calm"): shutil.copy2(f,r)
    Z=np.load(f"who/{w}/takes/{t}_rig.npz"); G=Z["G"]; B=[str(x) for x in Z["bones"]]; M=G[:,B.index("spine03")].astype(np.float32); R,p=M[:,:3,:3],M[:,:3,3]; x=np.load(r)["x"].astype(np.float32); n=len(x); L=np.einsum("fji,fnj->fni",R,x-p[:,None]); L=gf(L,s).astype(np.float32)
    ps=gf(p,.6).astype(np.float32); y=np.einsum("fij,fnj->fni",R,L)+p[:,None]; zl=x[...,2].min(); y[...,2]=np.maximum(y[...,2],.002); g=lambda q:np.linalg.norm(q[2:]-2*q[1:-1]+q[:-2],axis=2).mean()*1e3; print(a,"jerk mm",g(x[:,::7]).round(2),"->",g(y[:,::7]).round(2),flush=True); np.savez(f,x=y); open(f+".calm","w").write(str(s)); os.utime(r)
    h=d+t+"_h.npz"; rh=d+"raw/"+t+"_h.npz"
    if os.path.exists(h):
        if not os.path.exists(rh): shutil.copy2(h,rh)
        q=dict(np.load(rh)); 
        if q["d"].ndim==4 and len(q["d"])==n: q["d"]=gf(q["d"].astype(np.float32),min(s,1.2)).astype(np.float32); np.savez(h,**q)
