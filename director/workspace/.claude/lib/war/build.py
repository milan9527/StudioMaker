"""build.py : the four kinds of ships put together from the pieces of ship.Builder"""
import numpy as np,math; from geo import *; Z3=np.array([0,0,1.])
def common(s,chain=True):
    h=s.h; z=lambda y:float(s.deckz(0,y)); L=h.L/2; s.sails=[]; s.at.update(bow=(0,-L+1.2,z(-L+1.2)),mid=(0,0,z(0)),stern=(0,L-1.2,z(L-1.2)),bowtip=(0,-L-.055*h.B*1.6,z(-L)))
    for n,y in(("chain_bow",-L*.72),("chain_mid",0.),("chain_stern",L*.72)): s.at[n]=[(-float(h.bg(h.t(y)))-.12,y,float(h.zs(h.t(y)))-.22),(float(h.bg(h.t(y)))+.12,y,float(h.zs(h.t(y)))-.22)]
    s.at["rail"]=[(float(h.bg(h.t(y)))*g,float(y),float(h.zs(h.t(y)))+.085) for g in(-1,1) for y in np.linspace(-L*.9,L*.9,9)]
def side(s,y0,y1,inset=.06,n=24,sd=1): y=np.linspace(y0,y1,n); h=s.h; return np.stack([sd*(h.bg(h.t(y))-inset),y,h.zs(h.t(y))+.08],1)
def bitts(s,ys,inset=.45):
    b=s.b
    for y in ys:
        for g in(-1,1): x=g*(float(s.h.bg(s.h.t(y)))-inset); z=float(s.deckz(0,y)); b.beams("wale",[(x,y-.22,z-.05),(x,y+.22,z-.05)],[(x,y-.22,z+.55),(x,y+.22,z+.55)],.16,.16,up=(1,0,0),ch=.02); b.beam("wale",(x,y-.45,z+.36),(x,y+.45,z+.36),.11,.13); a=np.linspace(0,5*6.283,160); b.rope(np.stack([x+.125*np.cos(a),y-.22+.125*np.sin(a),z+.10+a/6.283*.045],1),.021)
def lou(s,_):
    h,b=s.h,s.b; common(s); s.hull(wales=(.45,.63,.91)); s.deck(-16.6,16.6); z=float(s.deckz(0,0)); D=z
    # fore deck: open, a low rail with shields outside; the parapet begins at the house
    for sd in(-1,1):
        s.rail(side(s,-16.2,-7.2,.10,22,sd),.80,sd*-1 if 0 else (1 if sd>0 else -1)); s.parapet(side(s,-7.0,13.2,.08,40,sd),1.30,inner=(1 if sd>0 else -1))
        P=side(s,-14.6,-8.0,-.10,5,sd); [s.shield(p+Z3*.42,np.array([sd,0,0.])) for p in wall(P,1.05)]
    yb=-16.35; xb=float(h.bg(h.t(yb)))-.25; s.rail(np.array([[-xb,yb,float(s.deckz(0,yb))],[0,yb,float(s.deckz(0,yb))],[xb,yb,float(s.deckz(0,yb))]]),.80,1)
    s.windlass(-14.6,float(s.deckz(0,-14.6))); bitts(s,(-13.0,-7.9,14.4)); [s.anchor((g*(float(h.bg(h.t(-15.4)))+.38),-15.4),1.5) for g in(-1,1)]; [b.rope(sag((g*(float(h.bg(h.t(-15.4)))+.38),-15.4,2.5),(g*1.2,-14.6,float(s.deckz(0,-14.6))+.78),.05),.024) for g in(-1,1)]
    s.coil((-2.35,-12.2,float(s.deckz(0,-12.2)))); s.coil((2.5,-11.6,z),.26,4); s.coil((1.9,14.4,float(s.deckz(0,14.4))),.3)
    # first storey (lu)
    x1=3.05; y0,y1=-5.6,11.2; h1=2.55; s.house(-x1,x1,y0,y1,D,h1,(5,8),("front","back")); z2=D+h1+.32; gx,g0,g1=3.95,y0-1.15,y1+.9; s.storey(-gx,gx,g0,g1,z2)
    b.beams("beamw",[(g*(gx-.12),y,D) for g in(-1,1) for y in(g0+.15,g1-.15)],[(g*(gx-.12),y,z2-.28) for g in(-1,1) for y in(g0+.15,g1-.15)],.17,.17,up=(1,0,0),ch=.02)
    C=np.array([[-gx,g0],[gx,g0],[gx,g1],[-gx,g1],[-gx,g0]]); rim=lambda C,z,H,**k:[s.parapet(np.linspace([*a,z],[*c,z],12),H,inner=1,**k) for a,c in zip(C[:-1],C[1:])]; rim(np.array([[-gx,g0],[gx-1.02,g0]]),z2,1.12); rim(C[1:],z2,1.12)
    s.ladder((gx-.55,g0-1.75,D),(gx-.55,g0-.05,z2),.72); s.at["ladder"]=(gx-.55,g0-1.75,D)
    # second storey (feilu)
    x2=2.25; y2,y3=-3.6,8.4; h2=2.3; s.house(-x2,x2,y2,y3,z2,h2,(3,6),("front","back")); z3=z2+h2+.30; kx,k0,k1=3.0,y2-.95,y3+.8; s.storey(-kx,kx,k0,k1,z3); C=np.array([[-kx,k0],[kx,k0],[kx,k1],[-kx,k1],[-kx,k0]]); rim(C[:3],z3,1.05,hide=False); rim(np.array([[kx,k1],[-kx+.95,k1]]),z3,1.05,hide=False); rim(C[3:],z3,1.05,hide=False); s.ladder((-kx+.5,k1+1.35,z2),(-kx+.5,k1+.05,z3),.66)
    # the sparrow chamber
    x4=1.55; y4,y5=-1.2,3.6; h3=2.1; s.house(-x4,x4,y4,y5,z3,h3,(3,3),("front","back"),post=.10); zr=s.tileroof(-x4,x4,y4,y5,z3+h3-.02,over=.85); s.at.update(deck2=(0,g0+.6,z2),deck3=(0,k0+.5,z3),roof=(0,1.2,zr),foredeck=(0,-9.5,float(s.deckz(0,-9.5))),command=(0,g0+.45,z2))
    for x in(-2.6,2.6): s.lantern((x,g0-.02,z2-.30))
    for x in(-1.9,1.9): s.lantern((x,k0-.02,z3-.28),.15,.22)
    for q in s.at["eaves"]: s.lantern(q,.13,.22)
    s.at.pop("eaves")
    # masts
    s.mast(-7.25,D,15.2,.24); s.sails.append(dict(w=7.6,h=10.5,n=9,y=-7.25,z=D+2.9,zd=D,hb=4.4,ht=D+14.7)); s.mast(12.9,float(s.deckz(0,12.9)),10.5,.17,name="mast2"); s.stays(-7.25,D+14.9,[(-4.0,-12.6,D+.6),(4.0,-12.6,D+.6),(-4.45,-3.5,D+.3),(4.45,-3.5,D+.3),(0,-16.2,float(s.deckz(0,-16.2))+.3)]); s.stays(12.9,D+10.2,[(-3.2,15.9,D+1.2),(3.2,15.9,D+1.2)])
    # weapons
    for sd in(-1,1): s.rack((sd*4.1,-5.2,D),(sd*4.1,-1.0,D),11 if s.lod<2 else 7); s.rack((sd*3.4,g0+1.4,z2),(sd*3.4,g0+4.6,z2),8 if s.lod<2 else 5,L=2.7); s.rack((sd*2.65,4.2,z3),(sd*2.65,7.2,z3),6,L=2.6)
    if s.lod<2: [s.crossbow(rot(z=g*90 if abs(g)>0 else 0,t=(g*(gx-.35),y,z2+.95),s=1.)) for g in(-1,1) for y in(4.,6.,8.)]
    # flags
    for sd in(-1,1):
        for y in(g0+.1,1.,g1-.1): s.flagpole((sd*(gx-.16),y,z2),4.2)
        s.flagpole((sd*(kx-.14),k0+.12,z3),4.4); s.flagpole((sd*(kx-.14),k1-.12,z3),4.4); s.flagpole((sd*(float(h.bg(h.t(-15.9)))-.3),-15.9,float(s.deckz(0,-15.9))),4.6); s.flagpole((sd*3.0,15.9,float(s.deckz(0,15.9))),5.2)
    s.flagpole((0,16.2,float(s.deckz(0,16.2))),7.5,.06,"banner")
    yb=16.35; xb=float(h.bg(h.t(yb)))-.25; s.rail(np.array([[-xb,yb,float(s.deckz(0,yb))],[0,yb,float(s.deckz(0,yb))],[xb,yb,float(s.deckz(0,yb))]]),.85,-1); [s.rail(side(s,13.4,16.2,.10,8,sd),.85,(1 if sd>0 else -1)) for sd in(-1,1)]
    s.rudder(h.L/2+.42,float(h.zs(1.))+.1,-1.3,1.5); [b.beam("wale",(g*.45,16.6,float(h.zs(1.))-.15),(g*.45,h.L/2+.75,float(h.zs(1.))-.15),.18,.2) for g in(-1,1)]
    ports(s,np.linspace(-9.6,9.6,13),.775,7.4,19.)
def wall(P,step): from ship import wall_path; return wall_path(P,step)[0]
def ports(s,ys,v,L,down,blade=1.0,port=True):
    from ship import oars_bag
    b,h=s.b,s.h
    for sd in(-1,1):
        t=h.t(ys); W,N=h.frame(t,np.full_like(t,v),sd); P=h.P(t,v,sd)
        if port:
            for p,w,n in zip(P,W,N): u=un(np.cross(w,n)); c=p+n*.055; q=.12; b.beams("wale",[c-u*q-w*q*1.3,c+u*q-w*q*1.3,c-u*q*1.4-w*q,c-u*q*1.4+w*q],[c-u*q+w*q*1.3,c+u*q+w*q*1.3,c+u*q*1.4-w*q,c+u*q*1.4+w*q],.06,.055,up=n,ch=.008); b.beam("tar",c-u*q,c+u*q,.24,.012,up=n)
        s.oars+=oars_bag(s.lod,P+N*.10,sd,L,blade,3)
    s.oardown=down
def dou(s,_):
    """breast wall on the gunwale with oar holes below, a raised fighting deck inside with its own wall, nothing overhead"""
    h,b=s.h,s.b; common(s); s.hull(wales=(.55,.88)); s.deck(-10.6,10.6); D=float(s.deckz(0,0))
    for sd in(-1,1): s.parapet(side(s,-8.2,8.6,.07,34,sd),1.0,inner=(1 if sd>0 else -1),shields=2.1 if s.lod<2 else 4.2)
    yb=-8.3; xb=float(h.bg(h.t(yb)))-.1; z=float(s.deckz(0,yb)); [s.parapet(np.linspace([a*xb,yb,z],[c*xb,yb,z],6),1.15,inner=1) for a,c in((-1,-.30),(.30,1))]
    # fighting deck
    gx,g0,g1=1.42,-5.2,6.0; z2=D+1.18; s.storey(-gx,gx,g0,g1,z2); b.beams("red",[(g*(gx-.08),y,D) for g in(-1,1) for y in np.linspace(g0+.1,g1-.1,7)],[(g*(gx-.08),y,z2-.25) for g in(-1,1) for y in np.linspace(g0+.1,g1-.1,7)],.13,.13,up=(1,0,0)); C=[(-gx,g0),(gx,g0),(gx,g1),(-gx,g1),(-gx,g0)]; [s.parapet(np.linspace([*a,z2],[*c,z2],10),.92,inner=1,hide=i!=2) for i,(a,c) in enumerate(((C[0],C[1]),(C[1],C[2]),(C[2],(.42,g1)),((-.42,g1),C[3]),(C[3],C[4])))]
    for g in(-1,1):          # boards close the space below
        n=int((g1-g0)/.25); c=g0+(np.arange(n)+.5)*(g1-g0)/n; b.beams("beamw",np.stack([0*c+g*(gx-.12),c,0*c+D],1),np.stack([0*c+g*(gx-.12),c,0*c+z2-.2],1),(g1-g0)/n-.006,.035,up=(g,0,0))
    s.ladder((0,g1+1.15,D),(0,g1+.06,z2),.66); s.at.update(deck2=(0,g0+.7,z2),command=(0,g0+.6,z2),foredeck=(0,-8.9,float(s.deckz(0,-8.9))))
    for sd in(-1,1): s.rack((sd*1.05,-2.6,z2),(sd*1.05,.4,z2),7 if s.lod<2 else 5,L=2.7); s.rack((sd*1.05,2.0,z2),(sd*1.05,5.0,z2),7 if s.lod<2 else 5,L=2.7)
    s.mast(-5.75,D,10.6,.16); s.sails.append(dict(w=5.0,h=7.4,n=8,y=-5.75,z=D+2.2,zd=D,hb=2.3,ht=D+10.2)); s.stays(-5.75,D+10.3,[(-2.0,-8.9,D+.5),(2.0,-8.9,D+.5),(-2.3,-2.5,D+.2),(2.3,-2.5,D+.2)])
    for sd in(-1,1):
        s.flagpole((sd*(gx-.1),g0+.12,z2),3.9); s.flagpole((sd*(gx-.1),g1-.12,z2),3.9); s.flagpole((sd*1.0,-10.1,float(s.deckz(0,-10.1))),3.9); s.flagpole((sd*1.35,10.0,float(s.deckz(0,10.0))),3.9)
    s.flagpole((0,10.2,float(s.deckz(0,10.2))),6.2,.05,"banner"); s.lantern((-.9,-10.1,D+2.2),.14,.2) if 0 else None; b.beam("black",(0,9.2,D),(0,9.2,D+2.3),.09,.09,up=(1,0,0)); b.beam("black",(0,9.25,D+2.25),(0,8.5,D+2.25),.07,.07); s.lantern((0,8.55,D+2.22),.15,.16); s.coil((.0,-9.4,float(s.deckz(0,-9.4))),.24,4); bitts(s,(-9.2,9.0),.35); s.windlass(-9.9,float(s.deckz(0,-9.9)),1.3); s.anchor((float(h.bg(h.t(-9.8)))+.34,-9.8),1.2)
    s.rudder(h.L/2+.32,float(h.zs(1.))+.1,-.85,1.1); ports(s,np.linspace(-7.,7.4,11),.60,4.3,31.,.85)
def zou(s,_):
    h,b=s.h,s.b; common(s); s.hull("hull","hull",wales=(.90,)); L=h.L
    t=np.linspace(.08,.94,13); 
    for q in t:          # ribs
        v=np.linspace(.0,.97,8); A=[h.P(q,v,sd)-np.array([sd*.03,0,-.01]) for sd in(-1,1)]; P=np.concatenate([A[0][::-1],[[0,A[0][0,1],float(h.zb(q))+.03]],A[1]]); b.pipe("wale",P,.024,k=6)
    Y=np.linspace(-L*.5+1.1,L*.5-.95,16); zf=np.maximum(h.zb(h.t(Y))+.07,.085); vv=(zf-h.zb(h.t(Y)))/(h.zs(h.t(Y))-h.zb(h.t(Y))); hwf=h.P(h.t(Y),vv,1)[:,0]-.01; n=7
    for i in range(n): b.sweep("deck",np.stack([(-1+(2*i+1)/n)*hwf,Y,zf+s.r.uniform(-.002,.002)-.022],1),np.repeat([[1.,0,0]],16,0),np.repeat([Z3],16,0),2*hwf/n-.005,.022)
    b.sheet("tar",np.stack([np.stack([-hwf,Y,zf-.02],1),np.stack([hwf,Y,zf-.02],1)],1),flip=True)
    for y in(-1.75,-.55,.65,1.85): w=float(h.bg(h.t(y)))-.035; z=float(h.zs(h.t(y)))-.13; b.beam("deck",(-w,y,z),(w,y,z),.24,.038); b.beam("wale",(0,y,.08),(0,y,z),.07,.07,up=(1,0,0)); s.at.setdefault("bench",[]).append((0,y,z+.02))
    for y0,y1 in((-L*.5+.02,-L*.5+1.15),(L*.5-1.0,L*.5-.02)):          # little decks fore and aft
        n=int((y1-y0)/.17); c=y0+(np.arange(n)+.5)*(y1-y0)/n; w=h.bg(h.t(c))-.03; zz=h.zs(h.t(c))-.012; b.beams("deck",np.stack([-w,c,zz],1),np.stack([w,c,zz],1),(y1-y0)/n-.004,.028)
    s.deckz=lambda x,y:np.where(np.abs(np.asarray(y)+0.)>L*.5-1.1,h.zs(h.t(y))+.002,np.maximum(h.zb(h.t(y))+.07,.085)); s.at.update(bow=(0,-L*.5+.6,float(h.zs(h.t(-L*.5+.6)))+.002),stern=(0,L*.5-.5,float(h.zs(h.t(L*.5-.5)))+.002),mid=(0,0,.085)); s.coil((.0,-L*.5+.55,float(h.zs(h.t(-L*.5+.55)))),.16,3,.012)
    from ship import oars_bag
    for sd in(-1,1): ys=np.array([-1.1,.1,1.3]); P=np.stack([sd*(h.bg(h.t(ys))-.02),ys,h.zs(h.t(ys))+.10],1); s.oars+=oars_bag(s.lod,P,sd,2.9,.62,5); b.beams("wale",P+[0,-.05,-.08],P+[0,-.05,.06],.03,.03,up=(1,0,0)); b.beams("wale",P+[0,.05,-.08],P+[0,.05,.06],.03,.03,up=(1,0,0))
    s.oardown=24.; b.poles("round",[(.12,L*.5-.55,1.25)],[(.05,L*.5+2.2,-.35)],.032,.030); b.beam("deck",(.055,L*.5+1.9,-.22),(.04,L*.5+2.9,-.72),.19,.022); b.beam("black",(.55*0+.45,L*.5-.35,.5),(.45,L*.5-.35,1.75),.045,.045,up=(1,0,0)); b.beam("black",(.45,L*.5-.33,1.72),(.45,L*.5-.75,1.72),.035,.035); s.lantern((.45,L*.5-.72,1.70),.11,.10)
def bundle(seed,lod,kind):
    """a sheaf of reeds or brushwood, 2.1 m along x, bound twice"""
    b=Bag(seed,lod); r=b.r; n=dict(reed=(150,60,16),twig=(46,26,9))[kind][lod]; L=2.1; R=.20; a=r.random(n)*6.283; q=R*np.sqrt(r.random(n)); k=(4,3,3)[lod]; fl=lambda x:1+.55*(np.abs(x)/1.05)**2.2
    if kind=="reed":
        x0=-L/2+r.normal(0,.07,n); x1=L/2+r.normal(0,.13,n); u=np.linspace(0,1,5); X=x0[:,None]+(x1-x0)[:,None]*u; c=np.stack([X,np.cos(a)[:,None]*q[:,None]*fl(X)+r.normal(0,.008,(n,5)),np.sin(a)[:,None]*q[:,None]*fl(X)+r.normal(0,.008,(n,5))],-1)
        for i in range(n): b.pipe("reed",c[i],np.array([.0065,.006,.0055,.0045,.003])*(1,1.5,3.)[lod],k=k)
        if lod<2:
            for i in range(0,n,2): p=c[i,-1]; d=un(c[i,-1]-c[i,-2]+r.normal(0,.05,3)); e=p+d*.22-Z3*.03; w=un(np.cross(d,r.normal(0,1,3)))*.016; b.add("reed",[p-w*.2,p+d*.11+w,e,p+d*.11-w],[[0,1,2,3]],np.array([[0,0,0],[.1,.01,0],[.2,0,0],[.1,-.01,0]]),.9,0.,False)
    else:
        for i in range(n):
            x0,x1=-L/2+r.normal(0,.12),L/2+r.normal(0,.2); u=np.linspace(0,1,7); X=x0+(x1-x0)*u; w=np.cumsum(r.normal(0,.010,(7,2)),0); P=np.stack([X,np.cos(a[i])*q[i]*fl(X)+w[:,0],np.sin(a[i])*q[i]*fl(X)+w[:,1]],1); rr=r.uniform(.006,.019)*(1,1.1,1.7)[lod]; b.pipe("twig",P,np.linspace(rr,rr*.4,7),k=k)
            if lod<2:
                for _ in range(2): j=r.integers(2,6); d=un(np.array([1.,*r.normal(0,.7,2)])); b.pipe("twig",np.array([P[j],P[j]+d*.14+r.normal(0,.01,3),P[j]+d*.30]),[rr*.5,rr*.35,.002],k=3)
    for x in(-.45,.45): f=np.linspace(0,2*6.283,40); b.pipe("rope1",np.stack([x+.02*(f/6.28-1),(R*1.02+.008)*np.cos(f),(R*1.02+.008)*np.sin(f)],1),.010,k=(6,4,3)[lod])
    return b
def meng(s,canopy):
    h,b=s.h,s.b; common(s); s.hull(wales=(.62,.90)); s.deck(-6.8,6.8,.22); D=float(s.deckz(0,0)); r=s.r
    # the load: reeds below, brushwood above, heaped between low side boards
    R_=[bundle(i,s.lod,"reed") for i in range(4)]; T_=[bundle(i,s.lod,"twig") for i in range(3)]; y0,y1=-3.9,4.3
    for lv in range(4):
        zz=D+.20+lv*.33; hw=float(h.bg(.5))-(.50 if canopy else .38)-lv*.24; nx=max(int(hw*2/.40),1)
        for iy,y in enumerate(np.arange(y0+1.05+.15*lv,y1-.9,1.72)):
            for ix in range(nx+1): x=(-hw+2*hw*ix/max(nx,1)) if nx else 0.; hh=float(np.interp(y+.0,[y0,y0+1.5,y1-1.5,y1],[.72,1.,1.,.72])); q=(R_ if lv<2 or r.random()<.35 else T_); s.b.merge(q[r.integers(len(q))],rot(x=r.uniform(0,360),y=r.normal(0,4),z=90+r.normal(0,5),t=(x+r.normal(0,.03),y+r.normal(0,.12),D+(zz-D)*hh+r.normal(0,.02)),s=r.uniform(.94,1.08)))
    for _ in range(0 if canopy else 9 if s.lod<2 else 4): s.b.merge(T_[r.integers(3)],rot(x=r.uniform(0,360),y=r.normal(0,9),z=90+r.normal(0,28),t=(r.normal(0,.4),r.uniform(y0+1,y1-1),D+1.50+r.normal(0,.05))))
    hw=float(h.bg(.5))-.16; [b.beams("beamw",[(g*hw,y,D) for y in np.linspace(y0,y1,6)],[(g*hw*1.0,y,D+1.0) for y in np.linspace(y0,y1,6)],.07,.07,up=(1,0,0)) for g in(-1,1)]; [b.beam("deck",(g*hw,y0-.1,D+z),(g*hw,y1+.1,D+z),.03,.16) for g in(-1,1) for z in(.2,.5,.8)]
    for y in np.linspace(y0+.9,y1-.9,4): x=np.linspace(-1,1,26); b.rope(np.stack([x*hw,y+.03*np.sin(x*5),D+.95+.86*np.sqrt(np.maximum(1-x**4,0))+.02*np.sin(x*19)],1),.014) if not canopy else None
    # jars of fish oil and sacks of sulphur by the mast
    for x,y in((-.75,-4.35),(-.28,-4.42),(.62,-4.35),(.3,4.75),(-.45,4.72)): b.lathe("hide",[(.001,0),(.14,0),(.19,.10),(.215,.24),(.19,.38),(.12,.45),(.125,.49),(.10,.50)],(x,y,float(s.deckz(0,y))),n=26,wob=.01); b.lathe("matting",[(.11,.49),(.13,.50),(.10,.545),(.02,.565),(.001,.565)],(x,y,float(s.deckz(0,y))),n=18,wob=.06)
    # hoops and the red cloth over everything
    import os; c=Bag(3,s.lod); q=np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)),"canopy.npz")); st=(1,2,6)[s.lod]; iy=np.unique(np.r_[np.arange(0,236,st),235]); ix=np.unique(np.r_[np.arange(0,112,st),111]); X=q["X"].astype(float)[iy][:,ix]; g=q["G"].astype(float)[iy][:,ix]; ny,nx=X.shape[:2]; W0=float(h.bg(.5))+.05; top=D+2.02; c.sheet("cloth",X,g,flip=False); s.canb=c; tie=np.clip(np.searchsorted(iy,q["tie"]),0,ny-1)
    for e in((X[0],X[-1],X[:,0],X[:,-1])): c.pipe("rope1",e+[0,0,.0],.011,k=(6,5,3)[s.lod])
    for g in(0,-1):          # ties to the gunwale
        for i in tie: p=X[i,g]; q=np.array([np.sign(p[0])*(float(h.bg(h.t(p[1])))+.02),p[1]+.12,float(h.zs(h.t(p[1])))-.05]); c.pipe("rope1",[p,(p+q)/2+[0,0,-.02],q],.008,k=4)
    if canopy: [b.pipe("bamboo",(lambda xx:np.stack([xx,np.full(24,y),D-.02+1.935*np.maximum(1-np.abs(xx/(float(h.bg(.5))-.03))**2.6,0)**.55],1))(np.sin(np.linspace(-1,1,24)*np.pi/2)*(float(h.bg(.5))-.03)),.022,k=6) for y in y0+(y1-y0)*np.arange(6)/5]
    # the bow full of great nails
    P=[]; A=h.P(0.,1.,1); zb,zt=float(h.zb(0.)),float(h.zs(0.)); ybow=A[1]; 
    for iz,zq in enumerate(np.linspace(zb+.10,zt-.10,5)):
        w=float(h.P(0.,(zq-zb)/(zt-zb),1)[0])-.10; yq=float(h.P(0.,(zq-zb)/(zt-zb),1)[1]); P+=[(x,yq-.06,zq) for x in np.linspace(-w,w,8)+(.05 if iz%2 else -.05)]
    for sd in(-1,1): t=np.linspace(.012,.10,5); P+=[tuple(q) for v in(.45,.75) for q in h.P(t,v,sd)+[sd*.05,0,0]]
    for p in P: p=np.array(p); d=un(np.array([p[0]*.35,-1.,r.normal(.05,.05)])); b.poles("iron",[p-d*.06],[p+d*r.uniform(.24,.33)],.0165,.003,k=6 if s.lod else 8,rings=3); b.lathe("iron",[(.040,0),(.040,.012),(.018,.016)],p+d*.0,d,10) if s.lod<2 else None
    s.at["nails"]=P; s.at.update(foredeck=(0,-5.6,float(s.deckz(0,-5.6)))); s.flagpole((.0,-6.55,float(s.deckz(0,-6.55))),3.4); s.flagpole((.75,5.9,float(s.deckz(0,5.9))),3.6); s.flagpole((-.75,5.9,float(s.deckz(0,5.9))),3.6)
    s.mast(-4.75,D,6.9,.105); s.sails.append(dict(w=3.5,h=4.7,n=7,y=-4.75,z=D+1.75,zd=D,hb=1.4,ht=D+6.6)); s.stays(-4.75,D+6.7,[(-1.2,-6.3,D+.4),(1.2,-6.3,D+.4),(-1.45,-2.9,D+.1),(1.45,-2.9,D+.1)]); s.rudder(h.L/2+.25,float(h.zs(1.))+.1,-.6,.8); ports(s,np.linspace(-4.,4.6,6),.72,3.4,27.,.7); s.at["tow"]=(0,h.L/2+.1,float(h.zs(1.))-.1); bitts(s,(-5.9,5.4),.3)
BUILD=dict(lou=lou,dou=dou,meng=meng,zou=zou)
