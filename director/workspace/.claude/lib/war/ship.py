"""ship.py : Eastern Han war ships.  s=Ship('lou'|'dou'|'meng'|'zou', lod=0|1|2, side='cao'|'wu', seed=0, canopy=True) ; bow to -y, water z=0, metres
s.root empty ; s.at[name] -> (3,) or (n,3) local ; s.deckz(x,y) height of the walking deck ; s.W(p) -> world ; s.set_sail(k,belly,yaw) k=0 furled..1 ; s.row(phase,lift) oars ; s.burn(k,fire0) ; s.light(k)
fleet([(kind,x,y,heading_deg)],lod,side,seeds) -> list of instancer empties with e['burnt'], e['lit'], e['fire0']"""
import sys,os,math,numpy as np; H_=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[p for p in(H_,os.path.dirname(H_)) if p not in sys.path]
from geo import *; from geo import Bag
SPEC=dict(lou=dict(L=34.,B=9.4,F=2.15,D=1.5,rise=(.60,.95),bow=.56,stern=.70,bot=(1.05,.55),flat=(.15,.86)),dou=dict(L=22.,B=4.9,F=1.35,D=.95,rise=(.75,.80),bow=.46,stern=.60,bot=(.95,.5),flat=(.22,.82)),
    meng=dict(L=14.2,B=3.0,F=.95,D=.65,rise=(.62,.45),bow=.42,stern=.58,bot=(.72,.35),flat=(.26,.80)),zou=dict(L=7.4,B=1.62,F=.52,D=.26,rise=(.36,.20),bow=.40,stern=.62,bot=(.36,.16),flat=(.30,.75)))
Z3=np.array([0,0,1.])
class Hull:
    def __init__(s,kind): k=SPEC[kind]; [setattr(s,a,b) for a,b in k.items()]; s.kind=kind
    def t(s,y): return np.clip(np.asarray(y,float)/s.L+.5,0,1)
    def bg(s,t):
        t=np.asarray(t,float); a=np.clip((.42-t)/.42,0,1); b=np.clip((t-.58)/.42,0,1); return s.B/2*(1-(1-s.bow)*a**2.3-(1-s.stern)*b**2.5)
    def zs(s,t): t=np.asarray(t,float); a,b=s.flat; return s.F+s.rise[0]*np.clip((a-t)/a,0,1)**1.9+s.rise[1]*np.clip((t-b)/(1-b),0,1)**1.8
    def zb(s,t): t=np.asarray(t,float); return -s.D+(s.D+s.bot[0])*np.clip((.26-t)/.26,0,1)**1.7+(s.D+s.bot[1])*np.clip((t-.76)/.24,0,1)**1.7
    def P(s,t,v,sd=1):
        t,v=np.broadcast_arrays(np.asarray(t,float),np.asarray(v,float)); g=s.bg(t); b=g*.66; x=b+(g-b)*(1-(1-np.clip(v,0,1))**2.1); zz=s.zb(t)+(s.zs(t)-s.zb(t))*v; y=(t-.5)*s.L-.055*s.B*np.clip((.12-t)/.12,0,1)**1.5*v*1.6+.05*s.B*np.clip((t-.90)/.10,0,1)**1.5*v; return np.stack([sd*x,y,zz],-1)
    def frame(s,t,v,sd):
        e=1e-3; Tt=s.P(np.minimum(t+e,1),v,sd)-s.P(np.maximum(t-e,0),v,sd); Tv=s.P(t,np.minimum(v+e,1),sd)-s.P(t,np.maximum(v-e,0),sd); W=un(Tv); N=un(np.cross(Tt,Tv)); N=N*np.sign(N[...,:1]*sd+1e-9); return W,N
def wall_path(P,step):
    """equal steps along a polyline -> points, directions"""
    P=np.asarray(P,float); d=np.linalg.norm(np.diff(P,axis=0),axis=1); s=np.r_[0,np.cumsum(d)]; n=max(int(round(s[-1]/step)),1); q=(np.arange(n)+.5)*s[-1]/n; X=np.stack([np.interp(q,s,P[:,c]) for c in range(3)],1); i=np.clip(np.searchsorted(s,q)-1,0,len(d)-1); return X,un(np.diff(P,axis=0)[i]),s[-1]/n
class Builder:
    """everything of wood, iron, hide as bags"""
    def __init__(s,kind,lod,side,seed): s.k=kind; s.lod=lod; s.side=side; s.h=Hull(kind); s.b=Bag(seed*17+3,lod); s.r=np.random.default_rng(seed+100); s.at={}; s.moor=[]; s.oars=[]
    # ------------------------------------------------ hull
    def hull(s,mat="hull",back="tar",open_=False,wales=(.60,.86)):
        h,b=s.h,s.b; st=(.35,.6,1.5)[s.lod]; nt=int(h.L/st); ns=max(int(round((h.F+h.D*.6+.3)/(.27 if h.kind!="zou" else .15))),4); g=(.0055,.0055,.004)[s.lod]; th=.05 if h.kind!="zou" else .024
        for sd in(-1,1):
            ve=np.linspace(0,1,ns+1)+np.r_[0,s.r.normal(0,.10/ns,ns-1),0]
            for i in range(ns):
                vm=(ve[i]+ve[i+1])/2; cuts=[0.]
                if s.lod<2:
                    q=s.r.uniform(3.,6.)/h.L
                    while q<1-.12: cuts.append(q); q+=s.r.uniform(4.8,7.2)/h.L
                cuts.append(1.)
                for a,c in zip(cuts,cuts[1:]):
                    t=np.linspace(a+.0006*(a>0),c-.0006*(c<1),max(int((c-a)*nt),3)); W,N=h.frame(t,np.full_like(t,vm),sd); C=h.P(t,vm,sd); w=(ve[i+1]-ve[i])*np.linalg.norm(h.P(t,ve[i+1],sd)-h.P(t,ve[i],sd),axis=1)/(ve[i+1]-ve[i])-g; b.sweep(mat,C+N*s.r.uniform(-.003,.003),W,N,w,th*s.r.uniform(.92,1.05),ch=.007)
                    if s.lod<2:          # two rows of nails at the butts, one along
                        tt=np.linspace(a+.006,c-.006,max(int((c-a)*h.L/(.34 if s.lod==0 else .55)),2)); W,N=h.frame(tt,np.full_like(tt,vm),sd); Q=h.P(tt,vm,sd); ww=np.interp(tt,t,w); rr=.0115 if h.kind!="zou" else .006
                        for o_ in(-.34,.34): b.domes("nail",Q+W*(ww*o_)[:,None]+N*(th+.001),N,rr)
        # the black lining seen through the seams, and the bottom
        t=np.linspace(0,1,nt+1); v=np.linspace(0,1,8); T,Vv=np.meshgrid(t,v,indexing="ij"); S1=[h.P(T,Vv,sd) for sd in(-1,1)]; X=np.concatenate([S1[0][:,::-1],S1[1]],1); X=np.concatenate([X[:,:8],np.stack([X[:,7]*(1-u)+X[:,8]*u for u in(.25,.5,.75)],1),X[:,8:]],1); X[...,0]*=1+.0; b.sheet(back,X,flip=False); 
        # transoms of short thick planks
        for te,sg in((0.,-1),(1.,1)):
            n=max(int(round((h.zs(te)-h.zb(te))/(.26 if h.kind!="zou" else .13))),3); v=np.linspace(0,1,n+1); A=h.P(te,(v[1:]+v[:-1])/2,-1); Bq=h.P(te,(v[1:]+v[:-1])/2,1); dz=np.linalg.norm(np.diff(h.P(te,v,1),axis=0),axis=1); upv=un(h.P(te,1.,1)-h.P(te,0.,1))*[0,1,1]; ex=.05 if h.kind!="zou" else .02; A=A-[ex,0,0]; Bq=Bq+[ex,0,0]; out=np.array([0,sg*1.,0]); b.beams("wale" if h.kind!="zou" else mat,A+out*.03,Bq+out*.03,dz-.005,.075 if h.kind!="zou" else .03,up=out-upv*(out@upv)/(upv@upv),ch=.010)
            if s.lod<2:
                for k in range(n):
                    x=np.linspace(A[k,0]+.1,Bq[k,0]-.1,max(int((Bq[k,0]-A[k,0])/.5),2)); b.domes("nail",np.stack([x,0*x+A[k,1]+sg*.0685,0*x+A[k,2]],1),out,.013)
        # wales: heavy rubbing timbers along the side
        for vv in wales:
            for sd in(-1,1): t=np.linspace(0,1,nt+1); W,N=h.frame(t,np.full_like(t,vv),sd); b.sweep("wale",h.P(t,vv,sd)+N*.045,W,N,.17 if h.kind!="zou" else .06,.095 if h.kind!="zou" else .03,ch=.022 if h.kind!="zou" else .008); tt=np.arange(.03,.97,.9/h.L); W,N=h.frame(tt,np.full_like(tt,vv),sd); s.lod<2 and b.domes("iron",h.P(tt,vv,sd)+N*(.141 if h.kind!="zou" else .076),N,.026 if h.kind!="zou" else .010)
        # gunwale cap
        for sd in(-1,1): t=np.linspace(0,1,nt+1); C=h.P(t,1.,sd)+[-sd*.05,0,.0]; w=.30 if h.kind!="zou" else .10; W=np.repeat([[1.,0,0]],len(t),0); b.sweep("red" if h.kind in("lou","dou") else "wale",C,W,np.repeat([Z3],len(t),0),w,.085 if h.kind!="zou" else .035,ch=.014)
    def deckz(s,x,y): return s.h.zs(s.h.t(y))-(.06 if s.k!="zou" else .30)
    def deck(s,y0,y1,w=.27,mat="deck",holes=()):
        """long planks following the sheer; top side at deckz"""
        h,b=s.h,s.b; n=int(h.B/2/w)+1; xs=(np.arange(-n,n+1))*w; yy=np.linspace(y0,y1,400); lim=h.bg(h.t(yy))-.16; st=(.5,.9,2.5)[s.lod]
        for x in xs:
            ok=lim>abs(x)-w/2+.02
            if not ok.any(): continue
            a,c=yy[ok].min(),yy[ok].max(); q=[a]; z=a+s.r.uniform(2.5,6.)
            while z<c-1.5 and s.lod<2: q.append(z); z+=s.r.uniform(5.,7.)
            q.append(c)
            for u,v in zip(q,q[1:]):
                Y=np.linspace(u+.002,v-.002,max(int((v-u)/st),2)+1); l=np.interp(Y,yy,lim); xl,xr=np.maximum(x-w/2+.0025,-l),np.minimum(x+w/2-.0025,l); ww=np.maximum(xr-xl,.004); C=np.stack([(xl+xr)/2,Y,s.deckz(0,Y)-.055+s.r.uniform(-.0015,.0015)],1); b.sweep(mat,C,np.repeat([[1.,0,0]],len(Y),0),np.repeat([Z3],len(Y),0),ww,.055,ch=.004)
                if s.lod==0:
                    yb=np.r_[np.arange(math.ceil(u/1.1)*1.1,v,1.1),u+.07,v-.07]; yb=yb[(yb>u+.03)&(yb<v-.03)]; l=np.interp(yb,yy,lim)
                    for o_ in(-.075,.075): k=np.abs(x+o_)<l-.04; b.domes("nail",np.stack([0*yb[k]+x+o_,yb[k],s.deckz(0,yb[k])-.0015],1),Z3,.0095,.002)
        Y=np.linspace(y0,y1,40); l=h.bg(h.t(Y))-.10; X=np.stack([np.stack([-l,Y,s.deckz(0,Y)-.065],1),np.stack([l,Y,s.deckz(0,Y)-.065],1)],1); b.sheet("tar",X,flip=True)
    # ------------------------------------------------ parapet with slits, hides, shields
    def parapet(s,P,H=1.25,slit=True,hide=True,inner=1,cren=True,mat="red",shields=0.,low=False):
        """P: foot line (n,3); inner=+1 when the inside is to the left of the walking direction"""
        b=s.b; X,T,dx=wall_path(P,.235); O=un(np.cross(T,Z3))*inner; n=len(X); bw=dx-.006; per=8; i=np.arange(n)%per; hi=np.where((i<5)|(not cren),H,H*.76); sl=slit&(i==2); jj=s.r.uniform(-.006,.006,n); k=~sl; 
        b.beams(mat,X[k]+Z3*.0,X[k]+Z3*(hi[k]+jj[k])[:,None],bw,.045,up=O[k],ch=.006)
        if sl.any():
            a=H*.42; c=H*.84; q=X[sl]; u=T[sl]; b.beams(mat,q,q+Z3*a,bw,.045,up=O[sl],ch=.006); b.beams(mat,q+Z3*c,q+Z3*H,bw,.045,up=O[sl],ch=.006)
            for g in(-1,1): b.beams(mat,q+Z3*a+u*g*(bw*.31+.008),q+Z3*c+u*g*(bw*.31+.008),bw*.30,.045,up=O[sl],ch=.005)
        P=np.asarray(P,float)
        for z,w in((.10,.10),(H*.66,.085)): b.sweep("beamw",P-0*Z3+Z3*z+np.repeat([O[0]],len(P),0)*0-_o(P,inner)*.022,np.repeat([Z3],len(P),0),-_o(P,inner),w,.05,ch=.008)
        Q,Tq,_=wall_path(P,1.88); Oq=un(np.cross(Tq,Z3))*inner; b.beams("beamw",Q-Oq*.085,Q-Oq*.085+Z3*(H*.98),.11,.11,up=Oq,ch=.012); 
        if s.lod<2: [b.domes("nail",X+Z3*z+O*.0225,O,.010) for z in(.10,H*.66)]
        if hide:          # raw hides nailed on the outer side
            Qh,Th,dh=wall_path(P,1.41); m=(9,5,3)[s.lod]
            for j,(p,t) in enumerate(zip(Qh,Th)):
                if s.r.random()<.22: continue
                o=un(np.cross(t,Z3))*inner; h0,h1=.05,H*(.60+.03*s.r.random()); u=np.linspace(-.5,.5,m); v=np.linspace(0,1,m); U,Vv=np.meshgrid(u,v,indexing="ij"); w=dh*.97; edge=np.minimum(.5-np.abs(U),np.minimum(Vv,1-Vv)*.6)*2; bul=.012+.030*S_(edge*2.2)+.006*np.sin(U*17+j)*S_(edge*3); wob=.018*np.sin(Vv*9+j*3)*(np.abs(U)*2)**4*np.sign(U); Y=p+t*(U*w+wob)[...,None]+Z3*(h0+(h1-h0)*Vv+.02*np.sin(U*11+j)*(Vv*2-1)**5)[...,None]+o*(.0225+bul)[...,None]; b.sheet("hide" if s.side=="cao" else "hidered",Y,thick=.006 if s.lod<2 else 0,flip=inner>0)
                if s.lod<2: e=[(a,c) for a in(-.47,-.16,.16,.47) for c in(.04,.96)]+[(a,c) for a in(-.48,.48) for c in(.35,.65)]; b.domes("iron",np.array([p+t*a*w+Z3*(h0+(h1-h0)*c)+o*.040 for a,c in e]),o,.017,.012)
        if shields:
            Qh,Th,_=wall_path(P,shields)
            for p,t in zip(Qh,Th): o=un(np.cross(t,Z3))*inner; s.shield(p+Z3*(H*.64)+o*.085,o)
    def shield(s,C,o,tilt=6.):
        """the double-arched shield of Han: wood covered with lacquered hide, iron rib and boss"""
        b=s.b; n,m=((17,9),(9,5),(5,3))[s.lod]; u=np.linspace(-1,1,n); v=np.linspace(-1,1,m); U,V=np.meshgrid(u,v,indexing="ij"); hw=.27*(1-.20*np.cos(U*np.pi*2)*.5-.35*np.clip(np.abs(U)-.72,0,1)**1.2*2.2+.05); t=un(np.cross(Z3,o)); d=.060*(1-V**2)+.02*(1-np.abs(V)); Y=C+t*(V*hw)[...,None]+Z3*(U*.46)[...,None]+o*d[...,None]; b.sheet("black" if s.r.random()<.5 else "red",Y,thick=.014 if s.lod<2 else 0,flip=True)
        if s.lod<2: b.pipe("iron",np.stack([C+Z3*z+o*(.084) for z in np.linspace(-.44,.44,12)]),.012); b.lathe("iron",[(.001,.05),(.03,.044),(.052,.025),(.060,.002),(.078,0)],C+o*.083,o,20); r=np.concatenate([Y[:,0],Y[-1,1:],Y[-2::-1,-1],Y[0,-2:0:-1]]); b.pipe("iron",r+o*.003,.008,k=6,wrap=True)
    def rail(s,P,H=.78,inner=1,mat="red",posts=1.25,bars=2):
        b=s.b; Q,T,_=wall_path(P,posts); P=np.asarray(P,float); Q=np.concatenate([P[:1],Q,P[-1:]]); b.beams(mat,Q,Q+Z3*H,.10,.10,up=(1,0,0),ch=.012); b.lathe and [b.lathe("bronze",[(.001,.10),(.02,.095),(.045,.06),(.05,.03),(.035,.012),(.055,0),(.055,-.01)],q+Z3*(H+.06),n=16) for q in Q] if s.lod<1 else None
        b.sweep(mat,P+Z3*(H-.02),_o(P,inner),np.repeat([Z3],len(P),0),.12,.07,ch=.016)
        for z in np.linspace(.22,H*.66,bars): b.sweep("beamw",P+Z3*z,_o(P,inner),np.repeat([Z3],len(P),0),.045,.055,ch=.008)
    # ------------------------------------------------ weapons
    def spear(s,a,d,L=2.9,kind="spear"):
        b=s.b; d=un(np.array(d,float)); a=np.array(a,float); e=a+d*L; b.poles("lacshaft",[a],[e],.0155,.0125,rings=6,wob=.006); sd=un(np.cross(d,[.3,1,.2])); q=np.cross(sd,d)
        def lance(o,l,w): k=np.array([(0,.014),(.16,w*.55),(.34,w),(.8,w*.45),(1.,.001)]); V=[];[V.append([o+d*l*x+sd*y,o+d*l*x+q*.006*(1-x)+0*sd,o+d*l*x-sd*y,o+d*l*x-q*.006*(1-x)]) for x,y in k]; V=np.array(V); b.add("blade",V,grid(5,4,True),np.stack([np.repeat(k[:,:1]*l,4,1),np.tile([1,0,-1,0],(5,1))*w,np.zeros((5,4))],-1),.5,0.,False)
        b.poles("iron",[e-d*.10],[e+d*.05],.019,.015); lance(e+d*.04,.24 if kind=="spear" else .20,.026)
        if kind=="ji":          # the side blade of the halberd
            o=e+d*.0; c=np.array([(0,.03,.0),(.10,.030,-.004),(.20,.022,-.012),(.285,.001,-.03)]); V=np.array([[o+sd*x+d*(z+y/2),o+sd*x+d*z+q*.005,o+sd*x+d*(z-y/2),o+sd*x+d*z-q*.005] for x,y,z in c]); b.add("blade",V,grid(4,4,True),np.stack([np.repeat(c[:,:1],4,1),np.tile([1,0,-1,0],(4,1))*.015,np.zeros((4,4))],-1),.5,0.,False); b.add("blade",o+np.einsum("ij,jk->ik",np.array([(-.018,.02),(.018,.02),(.018,-.16),(-.018,-.12)]),np.stack([sd,d])),[[0,1,2,3]],np.zeros((4,3)),.5,0.,False)
        elif s.lod<1: n=26; f=s.r.random(n)*6.283; P0=e-d*.02+(sd*np.cos(f)[:,None]+q*np.sin(f)[:,None])*.016; b.poles("tassel",P0,P0-Z3*.16+(sd*np.cos(f)[:,None]+q*np.sin(f)[:,None])*.03*s.r.random((n,1)),.0028,.001,k=4)
    def rack(s,P0,P1,n,z0=0.,L=3.0,lean=(0,0,0)):
        """a stand of spears and halberds"""
        b=s.b; P0,P1=np.array(P0,float),np.array(P1,float); t=un(P1-P0)
        for z in(.45,1.15): b.beam("black",P0+Z3*z,P1+Z3*z,.07,.06)
        for e in(P0,P1): b.beam("black",e,e+Z3*1.25,.08,.08,up=t); b.beam("black",e-np.cross(t,Z3)*.25+Z3*.04,e+np.cross(t,Z3)*.25+Z3*.04,.08,.07)
        for i,u in enumerate(np.linspace(.06,.94,n)): p=P0+(P1-P0)*u+np.cross(t,Z3)*.05; s.spear(p+Z3*.02,Z3+np.array(lean)+s.r.normal(0,.012,3),L*s.r.uniform(.94,1.05),"ji" if i%2 else "spear")
    def crossbow(s,M):
        b2=Bag(5,s.lod); b2.beam("black",(0,-.42,0),(0,.34,0),.045,.05); th=np.linspace(-1,1,13); P=np.stack([th*.46,-.38+.12*th**2,0*th+.012],1); b2.pipe("black",P,.016*(1-.45*np.abs(th)),k=8); b2.pipe("rope1",np.array([P[0],(0,-.03,.03),P[-1]]),.0025,k=4); b2.beam("bronze",(0,.02,-.005),(0,.10,-.005),.03,.09); b2.pipe("iron",[(0,-.42,.0),(.045,-.47,0),(0,-.52,0),(-.045,-.47,0)],.006,wrap=True,k=6); s.b.merge(b2,M)
    # ------------------------------------------------ houses
    def lattice(s,o,u,w,h,nrm,n=6,mat="red",paper=True,thick=.022):
        """lozenge lattice in a frame: o lower left corner, u along, nrm outwards"""
        b=s.b; fr=.055; b.beams(mat,[o+u*0,o+u*(w-fr),],[o+u*0+Z3*h,o+u*(w-fr)+Z3*h],fr,.05,up=nrm,ch=.006) if 0 else None
        c=lambda x,z:o+u*x+Z3*z; b.beams(mat,[c(fr/2,0),c(w-fr/2,0),c(0,fr/2),c(0,h-fr/2)],[c(fr/2,h),c(w-fr/2,h),c(w,fr/2),c(w,h-fr/2)],[fr]*4,.05,up=nrm,ch=.006); W,H=w-2*fr,h-2*fr; d=W/max(n,1); q=[]
        for s_ in(1,-1):
            for i in range(-int(H/d)-1,n+int(H/d)+2):
                x0=i*d; t0=max(0,(-x0 if s_>0 else x0-W)); t1=min(H,(W-x0 if s_>0 else x0)); 
                if t1-t0>.02: q.append((c(fr+x0+s_*t0,fr+t0)+nrm*.006*s_,c(fr+x0+s_*t1,fr+t1)+nrm*.006*s_))
        q=np.array(q); b.beams(mat,q[:,0],q[:,1],thick,thick*.8,up=nrm,ch=.002)
        if paper: X=np.array([[c(fr,fr),c(fr,h-fr)],[c(w-fr,fr),c(w-fr,h-fr)]])-nrm*.028; b.sheet("paper",X,flip=True)
    def house(s,x0,x1,y0,y1,z0,h,bays=(3,5),doors=("front",),mat="red",win=True,post=.125,brk=True):
        """posts, sill, boards below, lattice above, doors of four leaves, brackets under the eaves plate"""
        b=s.b; sides=dict(front=((x0,y0),(x1,y0)),right=((x1,y0),(x1,y1)),back=((x1,y1),(x0,y1)),left=((x0,y1),(x0,y0)))
        b.sheet("tar",np.array([[[x0+.08,y0+.08,z0],[x0+.08,y0+.08,z0+h]],[[x1-.08,y0+.08,z0],[x1-.08,y0+.08,z0+h]],[[x1-.08,y1-.08,z0],[x1-.08,y1-.08,z0+h]],[[x0+.08,y1-.08,z0],[x0+.08,y1-.08,z0+h]],[[x0+.08,y0+.08,z0],[x0+.08,y0+.08,z0+h]]]),flip=True) if not s.lit else None
        pc=set()
        for nm,(p,q) in sides.items():
            p,q=np.array([*p,z0],float),np.array([*q,z0],float); L=np.linalg.norm(q-p); u=(q-p)/L; o=np.cross(u,Z3); nb=bays[0] if nm in("front","back") else bays[1]; w=L/nb
            b.beam("beamw",p-u*.1+Z3*.10,q+u*.1+Z3*.10,.20,.20,ch=.016); b.beam(mat,p-u*.22+Z3*(h-.13),q+u*.22+Z3*(h-.13),.19,.24,ch=.018); b.beam("beamw",p+Z3*(h-.34),q+Z3*(h-.34),.10,.12,ch=.01)
            for i in range(nb+1):
                c=p+u*w*i; key=(round(c[0],2),round(c[1],2))
                if key not in pc: pc.add(key); b.poles(mat+"r",[c],[c+Z3*(h-.25)],post,post*.94,rings=3); b.lathe("bronze",[(post*1.02,.0),(post*1.16,.01),(post*1.16,.16),(post*1.02,.17)],c+Z3*.20,n=20) if s.lod<2 else None
                if brk and s.lod<2 and i<nb+1:          # one block, one arm, three blocks
                    t=c+o*.10+Z3*(h-.46); b.beam(mat,t-Z3*.0,t+Z3*.11,.17,.17,up=o); b.beam("black",t-u*.42+Z3*.17,t+u*.42+Z3*.17,.10,.11); [b.beam(mat,t+u*a+Z3*.225,t+u*a+Z3*.325,.135,.15,up=o) for a in(-.36,0,.36)]
            for i in range(nb):
                a=p+u*(w*i+post); ww=w-2*post; z1=h-.40; mid=(nm in doors)and(i==nb//2 or(nb>=5 and abs(i-nb//2)<=1))
                if mid:
                    nl=4 if ww>1.5 else 2; lw=ww/nl
                    for k in range(nl):
                        e=a+u*lw*k+Z3*.21+o*.0; zt=z1-.21; s.lattice(e+Z3*zt*.40,u,lw-.006,zt*.60,o,3,mat); m=3; bw=(lw-.11)/m; c=np.array([e+u*(.055+bw*(j+.5)) for j in range(m)]); b.beams(mat,c,c+Z3*zt*.40,bw-.003,.028,up=o,ch=.003); b.beams(mat,[e+u*.0275,e+u*(lw-.0335)],[e+u*.0275+Z3*zt*.40,e+u*(lw-.0335)+Z3*zt*.40],.055,.05,up=o); b.beam(mat,e+Z3*.04,e+u*(lw-.006)+Z3*.04,.05,.08)
                        if s.lod<2 and k in(1,2): r=e+u*(lw-.05 if k==1 else .045)+Z3*zt*.43+o*.035; b.lathe("bronze",[(.001,.022),(.02,.018),(.028,.0)],r,o,14); b.pipe("bronze",[r+o*.022+u*.035*math.cos(f)+Z3*(-.035+.035*math.sin(f)) for f in np.arange(16)/16*6.283],.005,wrap=True,k=6)
                elif win and i%2==(0 if nm in("left","right") else i%2):
                    zt=z1-.21; lo=zt*.46; nb_=max(int(ww/.2),2); bw=ww/nb_; c=np.array([a+u*bw*(j+.5)+Z3*.20 for j in range(nb_)]); b.beams(mat,c,c+Z3*lo,bw-.005,.04,up=o); b.beam("beamw",a+Z3*(.20+lo+.04),a+u*ww+Z3*(.20+lo+.04),.11,.09)
                    k=max(int(ww/.085),4); c=np.array([a+u*ww*(j+.5)/k+Z3*(.28+lo) for j in range(k)]); b.beams("black",c,c+Z3*(zt-lo-.07),.036,.036,up=o+u*.9999,ch=.003); X=np.array([[a+Z3*(.28+lo),a+Z3*z1],[a+u*ww+Z3*(.28+lo),a+u*ww+Z3*z1]])-o*.045; b.sheet("paper",X,flip=True)
                else: nb_=max(int(ww/.22),2); bw=ww/nb_; c=np.array([a+u*bw*(j+.5)+Z3*.20 for j in range(nb_)]); b.beams(mat,c,c+Z3*(z1-.20),bw-.005,.04,up=o); [b.beam("beamw",a+Z3*z+o*.035,a+u*ww+Z3*z+o*.035,.05,.09) for z in(.75,z1*.72)]; s.lod<2 and [b.domes("iron",c+Z3*(z-.20)+o*.061,o,.014) for z in(.75,z1*.72)]
    lit=False
    def storey(s,x0,x1,y0,y1,z,over=.0,th=.26):
        """a floor: joists that show their ends, edge beam, planks across"""
        b=s.b; ys=np.arange(y0+.35,y1-.2,.92); b.beams("beamw",np.stack([0*ys+x0-.14,ys,0*ys+z-.17],1),np.stack([0*ys+x1+.14,ys,0*ys+z-.17],1),.15,.18,ch=.012); [b.beam("red",a,c,.11,.24,ch=.014) for a,c in(((x0-.05,y0,z-.14),(x0-.05,y1,z-.14)),((x1+.05,y0,z-.14),(x1+.05,y1,z-.14)),((x0-.1,y0-.05,z-.14),(x1+.1,y0-.05,z-.14)),((x0-.1,y1+.05,z-.14),(x1+.1,y1+.05,z-.14)))]; n=int((y1-y0)/.24); w=(y1-y0)/n; c=y0+w*(np.arange(n)+.5); b.beams("deck",np.stack([0*c+x0,c,0*c+z-.024],1),np.stack([0*c+x1,c,0*c+z-.024],1),w-.005,.048,jit=.001,ch=.004); b.sheet("tar",np.array([[[x0+.05,y0+.05,z-.06],[x0+.05,y1-.05,z-.06]],[[x1-.05,y0+.05,z-.06],[x1-.05,y1-.05,z-.06]]]))
    def ladder(s,a,c,w=.72,n=None):
        """steep steps between two cheeks; a foot, c head"""
        b=s.b; a,c=np.array(a,float),np.array(c,float); d=c-a; hz=un(d*[1,1,0]); sd=np.cross(Z3,hz); n=n or int(d[2]/.235); nn=un(np.cross(sd,un(d)))
        for g in(-1,1): b.beam("beamw",a+sd*g*w/2+Z3*.02-un(d)*.0,c+sd*g*w/2+Z3*.05,.05,.22,up=nn*np.sign(nn[2]),ch=.01); b.poles("blackr",[a+sd*g*w/2+Z3*.85+d*.05],[c+sd*g*w/2+Z3*.85],.025); [b.poles("blackr",[a+d*q+sd*g*w/2],[a+d*q+sd*g*w/2+Z3*.85],.022) for q in(.06,.5,.97)]
        q=(np.arange(n)+.6)/n; P=a+d*q[:,None]; b.beams("deck",P-sd*w/2,P+sd*w/2,.23,.045,ch=.006)
    def tileroof(s,x0,x1,y0,y1,z,pitch=.52,over=.75,tiles=True,gable=.45):
        """hipped roof with a short ridge along y: boards, flat tiles in between, half-round tiles in rows, round ends, ridge"""
        b=s.b; X0,X1,Y0,Y1=x0-over,x1+over,y0-over,y1+over; hx=(X1-X0)/2; cx=(X0+X1)/2; ry0,ry1=Y0+hx*1.0,Y1-hx*1.0; 
        if ry1<ry0+.4: m=(ry0+ry1)/2; ry0,ry1=m-.2,m+.2
        prof=lambda d:pitch*hx*(d/hx)*(.74+.26*(d/hx)) ; lift=lambda e:.20*np.clip(1-e/1.5,0,1)**2
        def face(A,B,Ra,Rb,n):          # A,B eaves corners, Ra,Rb ridge ends
            A,B,Ra,Rb=[np.array(q,float) for q in(A,B,Ra,Rb)]; L=np.linalg.norm(B-A); k=max(int(L/.235),3); u=(np.arange(k)+.5)/k; dirn=un(np.cross(Z3,B-A)); m=(9,6,4)[s.lod]
            for j,uu in enumerate(u):
                x=uu*L; e=A+(B-A)*uu; la=np.linalg.norm((Ra-A)@un(B-A)); lb=np.linalg.norm((B-Rb)@un(B-A)); dep=abs((Ra-A)@dirn); d1=dep*min(1.,x/max(la,1e-6),(L-x)/max(lb,1e-6)); 
                if d1<.12: continue
                t=np.linspace(0,1,m); D=t*d1; ce=min(x,L-x); P=e+dirn*D[:,None]+Z3*(z+np.array([prof(q) for q in D])+lift(ce)*(1-t)**2)[:,None]; sl=un(np.gradient(P,axis=0)); N=un(np.cross(un(B-A),sl)); N*=np.sign(N[:,2:]); W=np.repeat([un(B-A)],m,0)
                b.sweep("beamw",P-N*.10,W,N,L/k+.004,.045,ch=0.)
                if tiles:
                    q0=Bag(j,s.lod); a=np.linspace(0,np.pi,(7,5,4)[s.lod]); R_=.066; nt=max(int(d1/.30),1); ends=np.linspace(0,d1,nt+1)
                    for c0,c1 in zip(ends,ends[1:]):
                        dd=np.array([c0-.03,c1]); Q=e+dirn*dd[:,None]+Z3*(z+np.array([prof(max(q,0)) for q in dd])+lift(ce)*(1-np.clip(dd/d1,0,1))**2)[:,None]; sw=un(np.cross(un(B-A),Q[1]-Q[0])); sw*=np.sign(sw[2]); rr=np.array([R_,R_*.86]); Y=Q[:,None]+(un(B-A)*np.cos(a)[None,:,None]+sw*np.sin(a)[None,:,None])*rr[:,None,None]-sw*.045; b.sheet("tile",Y,thick=.014 if s.lod<1 else 0,flip=False)
                        v=np.linspace(-1,1,5); Y=Q[:,None]+un(B-A)*(v*L/k*.5)[None,:,None]+un(B-A)*L/k*.5+sw*(.026*v**2-.045)[None,:,None]+sw*np.array([.016,0.])[:,None,None]; b.sheet("tile",Y,thick=.010 if s.lod<1 else 0,flip=False)
                    if s.lod<2: f=e-dirn*.035+Z3*(z+lift(ce)-.012); b.lathe("tile",[(.001,.018),(.018,.018),(.024,.010),(.050,.010),(.056,.018),(.070,.016),(.070,-.02)],f,-dirn,18)
                if s.lod<2: b.poles("round",[P[0]-N[0]*.16-sl[0]*.0],[P[min(m-1,3)]-N[2]*.16],.042)
        Ra,Rb=(cx,ry0,0),(cx,ry1,0); face((X0,Y1,0),(X0,Y0,0),Rb,Ra,1); face((X1,Y0,0),(X1,Y1,0),Ra,Rb,1); face((X0,Y0,0),(X1,Y0,0),Ra,Ra,1); face((X1,Y1,0),(X0,Y1,0),Rb,Rb,1)
        zr=z+prof(hx); b.beam("tile",(cx,ry0-.2,zr+.06),(cx,ry1+.2,zr+.06),.20,.22,ch=.03); b.poles("tile",[(cx,ry0-.3,zr+.19)],[(cx,ry1+.3,zr+.19)],.075); [b.beam("tile",(cx,y,zr+.10),(cx,y,zr+.52),.13,.26,up=(0,1,0),ch=.05) for y in(ry0-.22,ry1+.22)]
        for cxx,cyy,rr in((X0,Y0,ry0),(X1,Y0,ry0),(X0,Y1,ry1),(X1,Y1,ry1)): t=np.linspace(0,1,8); D=t*hx; P=np.array([cxx,cyy,0])+(np.array([cx,rr,0])-[cxx,cyy,0])*t[:,None]; P[:,2]=z+np.array([prof(q) for q in D])+.20*(1-t)**2+.075; b.pipe("tile",P,np.r_[.095,np.full(7,.08)],k=10)
        s.at.setdefault("eaves",[]).extend([(X0+.1,Y0+.1,z+.02),(X1-.1,Y0+.1,z+.02),(X0+.1,Y1-.1,z+.02),(X1-.1,Y1-.1,z+.02)]); return zr+.3
    def lantern(s,p,r=.17,chain=.30):
        """oiled silk on bamboo ribs, hangs from p"""
        b=s.b; p=np.array(p,float); b.pipe("rope1",[p,p-Z3*chain],.005,k=5); c=p-Z3*(chain+.25); th=np.linspace(-.9,.9,(15,9,5)[s.lod]); f=np.arange(49)/48*2*np.pi if s.lod<2 else np.arange(9)/8*2*np.pi; R=r*np.cos(th*.92)**.55*(1+.022*np.cos(th*58)); X=np.stack([R[:,None]*np.cos(f),R[:,None]*np.sin(f),np.repeat((th*.235)[:,None],len(f),1)],-1)*(1+.012*np.cos(f*12))[None,:,None]**np.array([1,1,0]); b.sheet("paper",c+X,flip=True); [b.lathe("blackr",[(.02,z-.03*g),(r*.62,z-.03*g),(r*.64,z),(r*.55,z+.02*g),(.02,z+.02*g)],c,n=24) for z,g in((.225,1),(-.225,-1))]; s.lod<2 and [b.poles("tassel",[c-Z3*.24+np.r_[s.r.normal(0,.006,2),0]],[c-Z3*.43+np.r_[s.r.normal(0,.014,2),0]],.0025,k=4) for _ in range(24 if s.lod<1 else 8)]; s.at.setdefault("lantern",[]).append(tuple(c))
    def block(s,p,d=(0,0,1)): b=s.b; p=np.array(p,float); d=un(np.array(d,float)); q=un(np.cross(d,[.2,1,.1])); b.beam("blackr",p-d*.11,p+d*.11,.10,.13,up=q,ch=.025); b.lathe("blackr",[(.001,-.04),(.052,-.04),(.04,0),(.052,.04),(.001,.04)],p,q,16); b.rope(smooth_line([p-d*.14,p+np.cross(d,q)*.075,p+d*.15,p-np.cross(d,q)*.075,p-d*.14],30),.011)
    def coil(s,p,r=.30,turns=5,rp=.020):
        n=turns*40; a=np.linspace(0,turns*2*np.pi,n); q=r*(1+.10*np.sin(a*.43)+.06*np.sin(a*1.7)); lay=np.floor(a/2/np.pi/2.0)*rp*1.75; P=np.stack([np.cos(a)*(q-.03*(a/6.283%2)),np.sin(a)*(q-.03*(a/6.283%2)),rp+lay+rp*.5*np.sin(a*3)*.3],1)+np.array(p); P[-20:]+=np.linspace(0,1,20)[:,None]*[.35,.1,0]; P[-20:,2]=np.linspace(P[-20,2],p[2]+rp,20); s.b.rope(P,rp)
    def rudder(s,y,ztop,zbot,w):
        b=s.b; b.poles("round",[(0,y,zbot)],[(0,y+.0,ztop+.55)],.11,.10,rings=4); n=max(int(w/.28),2); c=y+.08+(np.arange(n)+.5)*w/n; b.beams("wale",np.stack([0*c,c,np.linspace(zbot,zbot+.25,n)],1),np.stack([0*c,c,np.linspace(ztop-.9,ztop-1.3,n)],1),.065,w/n-.005,up=(0,1,0)); [b.beam("iron",(0,y-.13,z),(0,y+w*.9,z),.085,.07) for z in np.linspace(zbot+.4,ztop-1.45,3)]; b.beam("blackr",(0,y+.1,ztop+.42),(0,y-1.9,ztop+.62),.09,.10,ch=.02); s.at["tiller"]=(0,y-1.8,ztop+.64)
    def anchor(s,p,z):
        """wood with two arms, iron shod, and a stone stock; hangs at the bow"""
        b=s.b; x,y=p; b.beam("wale",(x,y,z+.95),(x,y,z-.75),.13,.15,ch=.015); 
        for g in(-1,1): q=np.array([(x,y,z-.72),(x+.0,y+g*.32,z-.55),(x,y+g*.62,z-.18),(x,y+g*.74,z+.10)]); b.pipe("wale",smooth_line(q,12),np.linspace(.085,.05,12),k=8); b.poles("iron",[q[2]],[q[3]+[0,g*.03,.12]],.062,.012)
        b.beam("stone",(x-.55,y,z+.72),(x+.55,y,z+.72),.17,.15,ch=.03); [b.rope(x_,.018) for x_ in [np.array([[x+a+.10*math.cos(f)*.0+.022*(f/6.28-1),y+.11*math.cos(f),z+.72+.11*math.sin(f)] for f in np.linspace(0,19,50)]) for a in(-.12,.12)]]
    def windlass(s,y,z,w=2.2):
        b=s.b; [b.beam("beamw",(g*w/2,y,z),(g*w/2,y,z+.85),.16,.24,up=(0,1,0),ch=.015) for g in(-1,1)]; b.poles("round",[(-w/2-.3,y,z+.62)],[(w/2+.3,y,z+.62)],.145,rings=3); [b.poles("blackr",[(x-.0,y-.5*math.cos(a),z+.62-.5*math.sin(a))],[(x,y+.5*math.cos(a),z+.62+.5*math.sin(a))],.028) for x in(-w/2-.2,w/2+.2) for a in(.5,2.07)]; a=np.linspace(0,11*6.283,420); s.b.rope(np.stack([a/6.283*.052-.28,y+.168*np.cos(a),z+.62+.168*np.sin(a)],1),.024)
    def mast(s,y,zd,H,r,sailh=None,name="mast"):
        b=s.b; b.poles("round",[(0,y,zd-.05)],[(0,y,zd+H)],r,r*.52,rings=8,wob=.02); b.beams("beamw",[(-.55,y-.24,zd+.06),(-.55,y+.24,zd+.06),(-.34,y-.3,zd+.06),(.34,y-.3,zd+.06)],[(.55,y-.24,zd+.06),(.55,y+.24,zd+.06),(-.34,y+.3,zd+.06),(.34,y+.3,zd+.06)],.16,.14); [b.lathe("iron",[(r*q,0),(r*q+.014,.004),(r*q+.014,.066),(r*q,.07)],(0,y,zd+H*h_),n=24) for h_,q in((.06,1.),(.30,.90),(.55,.78),(.80,.64))]; b.lathe("gilt",[(.001,.34),(.03,.30),(.055,.22),(.05,.14),(.075,.10),(.085,.02),(.06,0)],(0,y,zd+H),n=20); s.at[name]=(0,y,zd+H); s.block((0,y-r*.8,zd+H-.45))
    def stays(s,y,zt,L):
        for q in L: P=sag((0,y,zt),q,.25*np.linalg.norm(np.array(q)-[0,y,zt])/18,30); s.b.rope(P,.017); s.block(P[-3],P[-1]-P[-4])
    def flagpole(s,p,H,r=.035,name="flags",lean=(0,0,0),tip=True):
        p=np.array(p,float); q=p+np.array([lean[0],lean[1],1.])*H; s.b.poles("blackr",[p],[q],r,r*.6,rings=5,wob=.008); 
        if tip: d=un(q-p); s.b.poles("gilt",[q-d*.02],[q+d*.06],r*.8,r*.9); s.b.add("gilt",q+d*.06+np.array([[0,0,0],[.035,0,.10],[0,0,.30],[-.035,0,.10]]),[[0,1,2,3]],np.zeros((4,3)),.5,0.,False); s.b.add("gilt",q+d*.06+np.array([[0,0,0],[0,.035,.10],[0,0,.30],[0,-.035,.10]]),[[0,1,2,3]],np.zeros((4,3)),.5,0.,False)
        s.at.setdefault(name,[]).append(tuple(q)); s.at.setdefault(name+"_foot",[]).append(tuple(p))
def _o(P,inner):
    P=np.asarray(P,float); T=un(np.gradient(P,axis=0)); return un(np.cross(T,Z3))*inner
def oars_bag(lod,piv,sd,L,blade=.9,seed=0,mat="round"):
    """list of oars; each at its own pivot; the blade outwards"""
    O=[]
    for i,p in enumerate(piv):
        b=Bag(seed+i,lod); b.poles(mat,[(-L*.28,0,0)],[(L*.72-blade,0,0)],.030,.034,rings=3); x=np.linspace(0,1,6); w=np.array([.035,.075,.09,.095,.09,.06]); C=np.stack([L*.72-blade-.05+x*(blade+.05),0*x,0*x-.011],1); b.sweep("deck",C,np.repeat([[0,1.,0]],6,0),np.repeat([Z3],6,0),w*2,.024,ch=.005); O.append((b,np.array(p,float),sd))
    return O
class Ship:
    def __init__(s,kind,lod=1,side="cao",seed=0,canopy=True,lit=0.,coll=None,name=None,sails=True,hidden=False,Ms=None):
        import bpy,mats; s.kind,s.lod,s.side=kind,lod,side; s.B=Builder(kind,lod,side,seed); s.M=Ms or mats.Mats(lod,side); s.M.blackr=s.M.black; s.M.redr=s.M.red; s.M.lacshaft=s.M.black; s.M.tassel=s.M.hair; nm=name or f"{kind}{seed}"; s.root=bpy.data.objects.new(nm,None); s.root.empty_display_size=2.; s.coll=coll or bpy.context.scene.collection; s.coll.objects.link(s.root)
        from build import BUILD; BUILD[kind](s.B,canopy); s.at={k:np.array(v,float) for k,v in s.B.at.items()}; s.deckz=s.B.deckz; s.h=s.B.h
        s.objs=s.B.b.make(nm,s.M,s.coll,s.root); s.sail=[]; s.oar=[]; s.canopy=[]
        if getattr(s.B,"canb",None) is not None and canopy: s.canopy=s.B.canb.make(nm+".canopy",s.M,s.coll,s.root)
        for d in (s.B.sails if sails else []): s._sail(d,nm)
        if s.B.oars: s._oars(nm)
        s.all=s.objs+s.canopy+[o for S in s.sail for o in S["o"]]+s.oar; s.burn(0.,(0,-s.h.L/2,1.)); s.light(lit); s.row(.5,1.); s.set_sail(0.)
    def W(s,p): import bpy; from mathutils import Vector; bpy.context.view_layer.update(); return np.array(s.root.matrix_world@Vector(tuple(np.asarray(p,float))))
    def prop(s,k,v):
        for o in s.all: o[k]=v; o.update_tag()
    def burn(s,k,fire0=None): s.prop("burnt",float(k)); fire0 is not None and s.prop("fire0",[float(x) for x in fire0])
    def light(s,k): s.prop("lit",float(k))
    # ------------------------------------------------ sail of matting with battens; folds on the boom when down
    def _sailgeo(s,d,k,belly,yaw):
        b=Bag(7,s.lod); w,h,n=d["w"],d["h"],d["n"]; y,z0=d["y"],d["z"]; m=(25,13,7)[s.lod]; r=(7,5,3)[s.lod]; gap=.055+(h/n-.055)*k; zi=np.arange(n+1)*gap; X=np.linspace(-.5,.5,m); tp=lambda i:1-.10*(i/n)-.10*np.clip(i/n-.7,0,1); ca,sa=math.cos(yaw),math.sin(yaw); bel=lambda x,t:belly*k*w*.5*(1-(2*x)**2)*(.35+.65*np.sin(np.pi*np.clip(t,0,1)*.92+.1)); full=h/n; dep=.42*math.sqrt(max(full**2-gap**2,0))
        R=lambda P:np.stack([P[...,0]*ca-P[...,1]*sa,P[...,0]*sa+P[...,1]*ca+y,P[...,2]+z0],-1)
        for i in range(n):
            u=np.linspace(0,1,r); U,Xx=np.meshgrid(u,X,indexing="ij"); t=(i+U)/n; f=dep*np.sin(np.pi*U)*(1 if i%2 else -1)*(1+.10*np.sin(Xx*21+i)); sc=.045*k*np.sin(np.pi*U)*w*.12*(1+.2*np.sin(Xx*9+i*2)); P=np.stack([Xx*w*tp(i+U),-bel(Xx,t)-sc-.24+f,zi[i]+gap*U-.10*(1-k)*np.abs(Xx)*np.sin(i*1.7)],-1); g=np.stack([Xx*w,(i+U)*full,0*U],-1); b.sheet("sail",R(P),g,pid=.5,flip=True)
        for i in range(n+1):
            th=.030 if 0<i<n else .060; P=np.stack([X*(w*tp(i)+.25),-bel(X,np.full(m,i/n))-.24-(.030 if 0<i<n else 0.),np.full(m,zi[i])-.10*(1-k)*np.abs(X)*np.sin(i*1.7)],-1); b.pipe("bamboo" if 0<i<n else "round",R(P),th,k=(8,6,4)[s.lod])
            if s.lod<2 and k>=0:
                for q in np.linspace(-.46,.46,9): c=R(np.array([[q*w*tp(i),-bel(q,i/n)-.255,zi[i]]]))[0]; e=np.arange(8)/8*6.283; b.pipe("rope1",np.stack([0*e+c[0],c[1]+(th+.012)*np.cos(e),c[2]+(th+.012)*np.sin(e)],1),.006,k=4,wrap=True)
        for g in(-1,1):          # sheets: from every second batten to one point aft
            e=np.array([g*min(w*.5,d["hb"]*.95),y+d["h"]*.42,d["zd"]+.25]); kn=e+np.array([0,-.25*h*.5,.16*h+.3])*(.4+.6*k)
            for i in range(0,n+1,2): P=R(np.array([[g*(w*tp(i)+.25)/2,-.26,zi[i]]]))[0]; b.pipe("rope1",sag(P,kn,.06*np.linalg.norm(P-kn)*(1.6-k),12),.009,k=(6,5,3)[s.lod])
            b.pipe("rope1",sag(kn,e,.05,8),.014,k=(6,5,3)[s.lod])
        top=R(np.array([[0,-.24,zi[-1]]]))[0]; b.pipe("rope1",np.array([top,(0,y-.05,max(d["ht"],top[2]+.3))]),.016,k=(6,5,3)[s.lod]); return b
    def _sail(s,d,nm): b=s._sailgeo(d,1.,.2,0.); s.sail.append(dict(d=d,o=b.make(nm+".sail",s.M,s.coll,s.root),key=list(b.d)))
    def set_sail(s,k=1.,belly=.28,yaw=0.):
        from bk import put
        for S in s.sail:
            b=s._sailgeo(S["d"],k,belly,yaw)
            for o,q in zip(S["o"],S["key"]): put(o,np.concatenate(b.d[q]["V"]))
    def _oars(s,nm):
        al={}
        for b,p,sd in s.B.oars:
            for k,D in b.d.items(): al.setdefault(k,[]).append((np.concatenate(D["V"]),np.concatenate(D["F"]),np.concatenate(D["g"]),np.concatenate(D["p"]),np.concatenate(D["e"]),p,sd))
        from bk import mesh; s._od=[]
        for k,L in al.items():
            n0=np.r_[0,np.cumsum([len(a[0]) for a in L])]; o=mesh(nm+".oars."+k,np.concatenate([a[0] for a in L]),np.concatenate([a[1]+n for a,n in zip(L,n0)]),s.M(k),dict(g=np.concatenate([a[2] for a in L]),pid=np.concatenate([a[3] for a in L]),edge=np.concatenate([a[4] for a in L])),None,0,0,False,s.coll); o.parent=s.root; s.oar.append(o); s._od.append((o,L))
    def row(s,phase=0.,lift=0.,swing=22.,down=None):
        """phase in turns; lift 1 = oars out of the water and still"""
        from bk import put
        for o,L in getattr(s,"_od",[]):
            V=[]
            for i,(v,_,_,_,_,p,sd) in enumerate(L):
                ph=2*np.pi*(phase+.012*math.sin(i*2.3)); a=math.radians(swing)*math.sin(ph)*(1-lift); dn=s.B.oardown if down is None else down; e=math.radians(-dn+7*max(math.cos(ph),-.4)*(1-lift)+lift*(dn*.55)); d=np.array([math.cos(e)*math.cos(a),math.cos(e)*math.sin(a),math.sin(e)])*[sd,1,1]; w=un(np.cross(Z3,d)); u=np.cross(d,w); tw=math.radians(80 if math.cos(ph)<0 else 15)*(1-lift)+math.radians(20)*lift; w,u=w*math.cos(tw)+u*math.sin(tw),u*math.cos(tw)-w*math.sin(tw); V.append(v[:,:1]*d+v[:,1:2]*w+v[:,2:]*u+p)
            put(o,np.concatenate(V))
    def place(s,x=0,y=0,h=0,z=0,roll=0,pitch=0): s.root.location=(x,y,z); s.root.rotation_euler=(math.radians(pitch),math.radians(roll),math.radians(h))
    def faces(s): return sum(len(o.data.polygons) for o in s.all)
def chain(p0,p1,link=.22,slack=.12,**k): from chains import Chain; return Chain(p0,p1,link,slack,**k)
_LIB={}
def fleet(L,lod=2,side="cao",seeds=3,sail=0.,canopy=True,lit=0.):
    """instances: every kind is built once per seed and repeated; -> empties"""
    import bpy; R=[]; import mats; Ms=mats.Mats(lod,side,"f")
    for i,(k,x,y,h) in enumerate(L):
        key=(k,lod,side,(i*7)%seeds,canopy)
        if key not in _LIB: c=bpy.data.collections.new("lib."+".".join(map(str,key))); q=Ship(k,lod,side,key[3],canopy,coll=c,Ms=Ms); q.set_sail(sail); q.root.hide_render=False; _LIB[key]=(c,q)
        e=bpy.data.objects.new(f"{k}.{i}",None); e.instance_type="COLLECTION"; e.instance_collection=_LIB[key][0]; e.location=(x,y,0); e.rotation_euler=(0,0,math.radians(h)); e["burnt"]=0.; e["lit"]=float(lit); e["fire0"]=[0.,0.,0.]; bpy.context.scene.collection.objects.link(e); e["kind"]=k; R.append(e)
    return R
def proto(kind,lod=2,side="cao",seed=0,canopy=True): return _LIB[(kind,lod,side,seed,canopy)][1]
