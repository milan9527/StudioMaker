"""chains.py : what ties the ships together.  Chain(p0,p1,link=.22,slack=.12) .set(p0,p1,slack) ; ringbolt(pos,normal) ; Bridge(p0,p1,width) ; wreck() ; all take lod=, burnt=
world metres; every thing has .root / .objs"""
import numpy as np,math; from geo import *; Z3=np.array([0,0,1.])
def _mats(lod): import mats; m=mats.Mats(lod,"cao","c"); m.blackr=m.black; m.chainiron=None; m.chainiron=lambda:None; return m
def linkbag(lod,L=.22,seed=0,r=None):
    """one link along x, flat in xy, forged: thinner where it is welded, never quite even"""
    b=Bag(seed,lod); r=r or L*.088; W=L*.33; n=(40,24,14)[lod]; k=(14,10,6)[lod]; h=L/2-W; a=np.linspace(0,2*np.pi,n,endpoint=False); P=np.stack([np.cos(a)*W+np.sign(np.cos(a))*h*np.clip(np.abs(np.cos(a))*4,0,1),np.sin(a)*W,0*a],1); rr=r*(1+.05*np.sin(a*3+seed)+.04*np.sin(a*7+seed*2)-.10*np.exp(-((a-1.57)/.25)**2)+.14*np.exp(-((a-1.57)/.10)**2)); f=np.arange(k)/k*6.283; rr=rr[:,None]*(1+.035*np.cos(f*4+seed)); P+=np.array([0,0,1.])*(r*.12*np.sin(a*2+seed))[:,None]; b.pipe("chainiron",P,rr,k=k,wrap=True,up=(0,0,1)); return b
def _iron(m,M): return M.iron(m,.55,False,dist=.0028)
class Chain:
    def __init__(s,p0,p1,link=.22,slack=.12,lod=0,n=None,name="chain",coll=None,sub=None):
        """slack: sag in the middle as part of the span; n fixes the number of links (so the chain can be moved with set)"""
        from bk import mesh,Mat; s.L=link; s.pitch=link*.66*1.0+0; s.pitch=link-2*link*.088*1.05; s.v=[linkbag(lod,link,i) for i in range(5)]; M=_mats(lod); s.n=n or max(int(round(s._len(p0,p1,slack)/s.pitch)),1); s.D=[s.v[i%5].d["chainiron"] for i in range(s.n)]; V=[];F=[];g=[];k=0; r=np.random.default_rng(3)
        for i,D in enumerate(s.D): v=np.concatenate(D["V"]); V.append(v); F.append(np.concatenate(D["F"])+k); g.append(np.concatenate(D["g"])+r.random(3)*9); k+=len(v)
        s.r=r.normal(0,1,(s.n,3)); s.V=V; m=Mat("chain iron"); _iron(m,M); s.o=mesh(name,np.concatenate(V),np.concatenate(F),m,dict(g=np.concatenate(g),pid=np.zeros(k),edge=np.concatenate([np.concatenate([x for x in D["e"]]) for D in s.D])),None,0,0,True,coll); s.objs=[s.o]; s.root=s.o; s.set(p0,p1,slack)
    def _curve(s,p0,p1,sl,m=200): p0,p1=np.array(p0,float),np.array(p1,float); d=np.linalg.norm(p1-p0)*sl; return sag(p0,p1,d,m)
    def _len(s,p0,p1,sl): return np.linalg.norm(np.diff(s._curve(p0,p1,sl),axis=0),axis=1).sum()
    def set(s,p0,p1,slack=.12):
        from bk import put
        P=s._curve(p0,p1,slack); q=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]; at=(np.arange(s.n)+.5)*q[-1]/s.n; C=np.stack([np.interp(at,q,P[:,c]) for c in range(3)],1); T=np.stack([np.interp(at,q,np.gradient(P[:,c],q)) for c in range(3)],1); T=un(T); O=[]; w=min(slack*6,1)
        for i,(c,t) in enumerate(zip(C,T)): a=un(np.cross(Z3,t)+[1e-6,0,0]); b=np.cross(t,a); f=(math.pi/4 if i%2 else -math.pi/4)+s.r[i,0]*.10*w+.02; x=un(t+(a*s.r[i,1]+b*s.r[i,2])*.05*w); y=un(a*math.cos(f)+b*math.sin(f)-x*(x@(a*math.cos(f)+b*math.sin(f)))); z=np.cross(x,y); O.append(s.V[i]@np.stack([x,y,z])+c)
        put(s.o,np.concatenate(O)); s.ends=(C[0],C[-1])
def frameof(n,up=Z3): n=un(np.array(n,float)); u=un(np.array(up)-n*(np.array(up)@n)); x=np.cross(u,n); return np.stack([x,u,n],1)          # columns: across, up, outwards
def ringbolt(p,n=(0,-1,0),R=.30,r=.040,lod=0,tilt=18.,name="ringbolt",burnt=0.,coll=None):
    """a wrought plate with six bolts, a staple, and the great ring hanging in it; ring centre in .ring, its lowest point in .low"""
    import bpy; from bk import Mat; b=Bag(1,lod); M=_mats(lod); k=R/.30; w,h,t=.30*k,.42*k,.026*k; nx=(13,9,5)[lod]; 
    b.beam("iron",(0,-h/2,t/2),(0,h/2,t/2),w,t,up=(0,0,1),ch=.008*k); 
    for x in(-1,1):
        for y in(-1,0,1): c=np.array([x*w*.36,y*h*.38,t]); b.lathe("iron",[(.044*k,-.004),(.046*k,.006*k),(.030*k,.010*k)],c,n=22,wob=.03); b.lathe("iron",[(.027*k,.006*k),(.029*k,.014*k),(.026*k,.024*k),(.014*k,.032*k),(.001,.033*k)],c,n=20,wob=.05)
    a=np.linspace(-.35,math.pi+.35,30); sp=np.stack([0*a,np.cos(a)*.075*k,t+.02*k+np.sin(a)*.085*k],1); b.pipe("iron",sp,.030*k*(1+.06*np.sin(a*5)),k=14)
    n_=(96,48,24)[lod]; f=np.linspace(0,2*np.pi,n_,endpoint=False); kk=(20,12,8)[lod]; g=np.arange(kk)/kk*6.283; r_=np.random.default_rng(5); fac=np.cos(((g%(np.pi/4))-np.pi/8))**-.5; rr=r*(1+.045*np.sin(f*3+1)+.03*np.sin(f*8)+.05*np.exp(-((f-1.2)/.12)**2))[:,None]*fac[None]*(1+.016*r_.normal(0,1,(n_,1))); ti=math.radians(tilt); c=np.array([0,-R*math.cos(ti)*.0-(R-r-.02*k)*math.cos(ti),t+.085*k+(R-r)*math.sin(ti)*.5]); ex,ey=np.array([1.,0,0]),np.array([0,math.cos(ti),-math.sin(ti)]); P=c+np.cos(f)[:,None]*R*ex+np.sin(f)[:,None]*R*ey; b.pipe("bigiron",P,rr,k=kk,wrap=True,up=(0,0,1))
    A=np.eye(4); A[:3,:3]=frameof(n); A[:3,3]=p; M.bigiron=lambda m:M.iron(m,.5,False,dist=.0045); q=Bag(0,lod); q.merge(b,A); root=bpy.data.objects.new(name,None); (coll or bpy.context.scene.collection).objects.link(root); objs=q.make(name,M,coll,root); root["ring"]=list(A[:3,:3]@c+A[:3,3]); root["low"]=list(A[:3,:3]@(c-ey*R)+A[:3,3]); root["axis"]=list(A[:3,:3]@np.cross(ex,ey)); [o.__setitem__("burnt",burnt) for o in objs]; return root
class Bridge:
    def __init__(s,p0,p1,width=2.6,lod=0,burnt=0.,seed=0,name="bridge",coll=None,rope=True):
        """broad planks side by side from deck edge p0 to deck edge p1, on three cross timbers, spiked and lashed"""
        import bpy; b=Bag(seed,lod); p0,p1=np.array(p0,float),np.array(p1,float); d=p1-p0; L=np.linalg.norm(d); t=d/L; a=un(np.cross(Z3,t)); nz=np.cross(t,a); n=int(round(width/.40)); w=width/n; s.top=.14; r=b.r
        for i in range(n):
            x=-width/2+(i+.5)*w; e0,e1=-.55-r.uniform(0,.30),L+.55+r.uniform(0,.30); u=np.linspace(e0,e1,(16,8,4)[lod]); ww=w-.014-.03*np.abs(np.sin(u*1.3+i))*r.random(); zz=.10-.018*np.sin(np.clip(u/L,0,1)*np.pi)+r.uniform(-.006,.006)+.01*np.sin(u*2+i*3); C=p0+t*u[:,None]+a*(x+.006*np.sin(u*1.7+i))[:,None]+nz*zz[:,None]; b.sweep("newwood",C,np.repeat([a],len(u),0),np.repeat([nz],len(u),0),ww,.068,ch=.009)
            for v in(-.18,L*.5,L+.18): zq=.10+.068-(.018 if abs(v-L/2)<.1 else 0)+.004; b.domes("iron",[p0+t*(v+r.normal(0,.02))+a*(x+o)+nz*zq for o in(-w*.27,w*.27)],nz,.017,.009)
        for v in(-.18,L*.5,L+.18): c=p0+t*v+nz*.035; b.beam("wale",c-a*(width/2+.2),c+a*(width/2+.2),.16,.125,ch=.015)
        for v in(-.18,L+.18):
            for g in(-1,1):
                f=np.linspace(0,4*6.283,110); c=p0+t*v+a*g*(width/2+.09)+nz*.035; b.rope(c+t*(.095*np.cos(f))[:,None]+nz*(.078*np.sin(f))[:,None]+a*((f/6.283-2)*.036)[:,None],.016)
        s.root=bpy.data.objects.new(name,None); (coll or bpy.context.scene.collection).objects.link(s.root); M=_mats(lod); s.objs=b.make(name,M,coll,s.root); s.burn(burnt,p0)
    def burn(s,k,fire0=None): [(o.__setitem__("burnt",float(k)),fire0 is not None and o.__setitem__("fire0",[float(x) for x in fire0]),o.update_tag()) for o in s.objs]
class Wreck:
    def __init__(s,lod=0,seed=0,name="wreck",coll=None,ember=0.):
        """the burnt bow of a fighting ship standing out of the water: bow to -y, water z=0; anchors at['ring'] in front, at['top']"""
        import bpy,ship; h=ship.Hull("dou"); b=Bag(seed,lod); r=b.r; ns=9; st=.25
        def end(w,t,k=.9): x=(t[-1]-t)*h.L; return w*(.25+.75*S_(x/k+.02))
        tilt=rot(x=-9,y=10,t=(0,8.2,-1.15)); q=Bag(seed+1,lod)
        for sd in(-1,1):
            ve=np.linspace(0,1,ns+1)
            for i in range(ns):
                te=r.uniform(.13,.40)+(.06 if i<5 else -.05); vm=(ve[i]+ve[i+1])/2
                if i>6 and r.random()<.45: continue
                t=np.linspace(0,te,max(int(te*h.L/st),4)); W,N=h.frame(t,np.full_like(t,vm),sd); w=(ve[i+1]-ve[i])*np.linalg.norm(h.P(t,1.,sd)-h.P(t,0.,sd),axis=1)-.012; q.sweep("hull",h.P(t,vm,sd)+N*(r.uniform(-.01,.01)+.06*r.random()*S_(t/te*3-2))[:,None],W,N,end(w,t)*(1-.05*np.abs(np.sin(t*90+i))),.05*(.55+.45*S_((te-t)*h.L/1.2+.2)),ch=.008)
            for te_ in np.arange(.03,.42,.045): v=np.linspace(0,r.uniform(.55,1.12),9); P=h.P(te_,np.minimum(v,1.),sd)-np.array([sd*.06,0,0])+np.array([0,0,1.])*np.maximum(v-1,0)[:,None]*1.5; W_=np.repeat([[0,1.,0]],9,0); N_=un(np.cross(np.gradient(P,axis=0),W_)); q.sweep("wale",P,W_,N_,.13*(1-.5*S_(v/v[-1]*4-3)),.10,ch=.012)
            t=np.linspace(0,r.uniform(.2,.36),14); W,N=h.frame(t,np.full_like(t,.88),sd); q.sweep("wale",h.P(t,.88,sd)+N*.05,W,N,end(np.full(14,.17),t,.5),.095,ch=.02)
        n=5; v=np.linspace(0,1,n+1); 
        for k in range(n): a_,c_=h.P(0.,(v[k]+v[k+1])/2,-1),h.P(0.,(v[k]+v[k+1])/2,1); u=np.linspace(0,1 if k<3 else r.uniform(.55,.8),9); P=a_+(c_-a_)*u[:,None]+[0,-.03,0]; q.sweep("wale",P,np.repeat([[0,0,1.]],9,0),np.repeat([[0,-1.,0]],9,0),(.0+np.linalg.norm(h.P(0.,v[k+1],1)-h.P(0.,v[k],1))-.01)*(1 if k<3 else 1-.6*S_(u*4/u[-1]-3)),.085,ch=.012)
        xs=(np.arange(7)-3)*.27; 
        for x in xs:
            a_=-h.L/2+.25+.5*(abs(x)>.7); e=a_+r.uniform(.8,4.6); 
            if r.random()<.2: continue
            Y=np.linspace(a_,e,12); q.sweep("deck",np.stack([0*Y+x,Y,h.zs(h.t(Y))-.12+.0*Y],1),np.repeat([[1.,0,0]],12,0),np.repeat([Z3],12,0),.255*(.2+.8*S_((e-Y)/.7+.03)),.055,ch=.006)
        for _ in range(7): p=np.array([r.uniform(-1.3,1.3),r.uniform(-9,-4),r.uniform(.5,1.5)]); d=un(r.normal(0,1,3)*[1,1,.55]+[0,0,.3]); l=r.uniform(1.,2.6); u=np.linspace(0,l,8); q.sweep("beamw",p+d*u[:,None],np.repeat([un(np.cross(d,[.1,.2,1]))],8,0),np.repeat([un(np.cross(d,un(np.cross(d,[.1,.2,1]))))],8,0),.15*(1-.7*S_(u/l*3-2)),.13*(1-.5*u/l),ch=.014)
        q.poles("round",[(.35,-5.9,-.2)],[(1.5,-4.6,4.1)],.15,.07,rings=7,wob=.03); b.merge(q,tilt)
        s.root=bpy.data.objects.new(name,None); (coll or bpy.context.scene.collection).objects.link(s.root); s.M=_mats(lod); s.objs=b.make(name,s.M,coll,s.root); [(o.__setitem__("burnt",1.5 if not ember else 1.),o.__setitem__("fire0",[0.,0.,1.])) for o in s.objs]; f=lambda p:tilt[:3,:3]@np.array(p,float)+tilt[:3,3]; zz=(h.zs(0.)+h.zb(0.))/2; y=float(h.P(0.,.55,1)[1]); s.at=dict(ring=f((0,y-.115,float(zz)+.12)),ringn=tilt[:3,:3]@np.array([0,-1.,.0]),top=f((0,-h.L/2+1,float(h.zs(.05)))))
