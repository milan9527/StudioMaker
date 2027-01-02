"""props.py : things for hands, tables, decks, the altar.  Every maker returns a Prop: .root (empty to place/parent), .objs, .at (dict of points, local metres), .light(k), .lamps(watt), .flicker(t)
standing things: origin on the ground in the middle, front to -y.  Hand-held things: origin in the middle of the grip, long axis +z, flat side or edges as noted per function."""
import sys,os,math,numpy as np; H_=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[p for p in(H_,os.path.dirname(H_)) if p not in sys.path]
from geo import *; Z3=np.array([0,0,1.])
class Prop:
    def __init__(s,name,b,lod=0,at={},coll=None,Ms=None):
        import bpy,mats; s.M=Ms or mats.Mats(lod,"cao","p"); s.M.blackr=s.M.black; s.M.redr=s.M.red; s.M.tassel=s.M.hair; s.M.lacshaft=s.M.black; s.at={k:np.array(v,float) for k,v in at.items()}; s.coll=coll or bpy.context.scene.collection; s.root=bpy.data.objects.new(name,None); s.coll.objects.link(s.root); s.objs=b.make(name,s.M,s.coll,s.root); s.L=[]; s.fl=None; s.light(0.)
    def light(s,k): [(o.__setitem__("lit",float(k)),o.update_tag()) for o in s.objs]; [setattr(l.data,"energy",s.P*k) for l in s.L]
    def lamps(s,watt=6.,col=(1.,.50,.20),r=.012,k=1.):
        """a small lamp in every flame"""
        import bpy; s.P=watt
        for i,p in enumerate(np.atleast_2d(s.at["flame"])): l=bpy.data.objects.new(f"{s.root.name}.fl{i}",bpy.data.lights.new("flame","POINT")); s.coll.objects.link(l); l.parent=s.root; l.location=p; l.data.color=col; l.data.shadow_soft_size=r; l.data.energy=watt*k; s.L.append(l)
        s.light(k); return s
    def flicker(s,t,amp=1.,wind=(0,0)):
        """the flames lick and lean; call it per picture"""
        from bk import put
        o=[q for q in s.objs if ".flame" in q.name]
        if not o: return
        o=o[0]; 
        if s.fl is None: v=np.zeros(len(o.data.vertices)*3,np.float32); o.data.vertices.foreach_get("co",v); s.fl=v.reshape(-1,3).astype(float); F=np.atleast_2d(s.at["flame"]); s.fi=np.linalg.norm(s.fl[:,None]-F[None],axis=2).argmin(1); s.fb=np.array([s.fl[s.fi==i,2].min() for i in range(len(F))]); s.fh=np.array([np.ptp(s.fl[s.fi==i,2]) for i in range(len(F))])
        V=s.fl.copy(); i=s.fi; h=V[:,2]-s.fb[i]; u=h/s.fh[i]; n=lambda a,b:np.sin(t*a+i*b)+.6*np.sin(t*a*1.73+i*b*2.1+1.3); V[:,2]=s.fb[i]+h*(1+.13*amp*n(9.,1.7)); V[:,0]+=(.0045*amp*n(6.3,2.3)+wind[0])*u**1.8+.0016*amp*np.sin(u*9-t*16+i); V[:,1]+=(.0045*amp*n(5.1,3.1)+wind[1])*u**1.8; put(o,V)
        for j,l in enumerate(s.L): l.data.energy=s.P*(1+.09*amp*(math.sin(t*9+j*1.7)+.6*math.sin(t*15.6+j*3.6+1.3)))
def flame(b,p,h=.055,r=.0085):
    u=np.linspace(0,1,18); prof=r*np.sin(np.pi*np.clip(u,.0,1)**.62)**.9*(1-.35*u)+.0004; k=14; f=np.arange(k)/k*6.283; V=np.stack([prof[:,None]*np.cos(f),prof[:,None]*np.sin(f),np.repeat((u*h)[:,None],k,1)],-1)+np.array(p); b.add("flame",V,grid(18,k,True),np.stack([np.repeat(u[:,None],k,1),np.zeros((18,k)),np.zeros((18,k))],-1),.5,0.,True); b.pipe("ink",np.array([p,np.array(p)+[.001,.0,.010]])-np.array([0,0,.006]),.0012,k=6)
# ------------------------------------------------ table and wine
def table(lod=0,w=1.25,d=.50,h=.30,**k):
    """low lacquer table on two rows of bent legs, turned-up ends; top at at['top']"""
    b=Bag(1,lod); x=np.linspace(-w/2,w/2,40); z=h-.032+.030*np.clip((np.abs(x)-w/2+.07)/.07,0,1)**2; b.sweep("lacq",np.stack([x,0*x,z],1),np.repeat([[0,1.,0]],40,0),un(np.stack([-np.gradient(z,x),0*x,0*x+1],1)),d,.030,ch=.007); [b.beam("lacqredplain",(-w/2+.05,g*(d/2-.012),h-.050),(w/2-.05,g*(d/2-.012),h-.050),.022,.036,ch=.004) for g in(-1,1)]
    for sx in(-1,1):
        xx=sx*(w/2-.15); b.beam("lacqredplain",(xx,-d/2+.0,.018),(xx,d/2,.018),.050,.036,ch=.006); b.beam("lacqredplain",(xx,-d/2+.02,h-.045),(xx,d/2-.02,h-.045),.045,.028,ch=.005)
        for y in np.linspace(-d/2+.045,d/2-.045,7): u=np.linspace(0,1,10); b.pipe("lacqredplain",np.stack([xx+.022*np.sin(u*np.pi*2)*sx,0*u+y,.03+u*(h-.085)],1),.0095,k=10)
    return Prop("table",b,lod,dict(top=(0,0,h-.002)),**k)
def earcup(lod=0,wine=True,L=.155,**k):
    """ear cup: oval, two level wings; black outside, red inside; origin under the foot"""
    b=Bag(2,lod); W=L*.64; n=(56,32,16)[lod]; f=np.arange(n)/n*6.283; pr=[(.34,.0),(.36,.0),(.40,.006),(.66,.018),(.88,.038),(1.,.053)]; o=np.array([[ (L/2*r*math.cos(a),W/2*r*math.sin(a),z+.003*math.cos(a)**2*(r>.9)) for a in f] for r,z in pr]); b.add("lacqplain",o,grid(len(pr),n,True),o,.3); t=.0045; pi=[(1.,.053),(.965,.0535),(.93,.050),(.82,.036),(.58,.018),(.30,.0095),(.001,.0085)]; i=np.array([[(L/2*r*math.cos(a),W/2*r*math.sin(a),z+.003*math.cos(a)**2*(r>.9)) for a in f] for r,z in pi]); b.add("lacqred",i,grid(len(pi),n,True),i,.3)
    for sg in(-1,1):          # the ears
        a=np.linspace(np.pi*.24,np.pi*.76,16); q=(a-np.pi/2)/(np.pi*.26); inn=np.stack([L/2*.985*np.cos(a),W/2*.985*np.sin(a),0*a+.0515],1); out=inn+np.stack([.02*L*np.cos(a),.021*np.sqrt(np.maximum(1-np.abs(q)**5,0))+.0006,.0025+0*a],1); X=np.stack([inn*(1-v)+out*v for v in(0,.35,.7,1.)],1)*[1,sg,1]; b.sheet("lacqred",X,thick=.0042,flip=sg<0)
    b.lathe("lacqplain",[(.030,.0015),(.031,0),(.026,0),(.025,.002)],(0,0,0),n=32); b.d and None
    if wine: m=np.array([[(L/2*r*math.cos(a)*.80,W/2*r*math.sin(a)*.80,.0340) for a in f] for r in(1.,.5,.01)]); b.add("wine",m,grid(3,n,True),m,.5)
    return Prop("earcup",b,lod,dict(top=(0,0,.055)),**k)
def zun(lod=0,ladle=True,**k):
    """gilt bronze wine vessel on three bear feet, rings at the sides, ladle inside"""
    b=Bag(3,lod); R=.125; b.lathe("bronze",[(.001,.035),(.10,.035),(R,.040),(R,.062),(R+.0045,.064),(R+.0045,.074),(R,.076),(R-.001,.118),(R+.004,.120),(R+.004,.128),(R,.130),(R,.185),(R+.005,.188),(R+.005,.200),(R-.005,.201),(R-.006,.19),(R-.007,.05),(.001,.046)],n=72)
    for i in range(3): a=i*2.094+.5; c=np.array([math.cos(a)*.098,math.sin(a)*.098,0]); b.lathe("gilt",[(.001,0),(.017,.0),(.021,.006),(.015,.018),(.021,.030),(.024,.040),(.012,.047),(.001,.048)],c,n=18,wob=.10)
    for g in(-1,1): c=np.array([g*(R+.004),0,.158]); b.lathe("gilt",[(.022,-.002),(.020,.006),(.008,.010),(.001,.010)],c,(g,0,0),18); f=np.arange(28)/28*6.283; b.pipe("bronze",c+np.stack([0*f+g*.011,.020*np.cos(f),.020*np.sin(f)-.019],1),.0033,wrap=True,k=8)
    f=np.arange(48)/48*6.283; m=np.array([[((R-.008)*r*math.cos(a),(R-.008)*r*math.sin(a),.150) for a in f] for r in(1.,.5,.01)]); b.add("wine",m,grid(3,48,True),m,.5)
    if ladle: u=np.linspace(0,1,24); P=np.stack([.035+.14*u**1.4,-.02+0*u,.150+.20*np.sin(u*1.45)],1); b.sweep("gilt",P,np.repeat([[0,1.,0]],24,0),un(np.cross(np.repeat([[0,1.,0]],24,0),np.gradient(P,axis=0))),.011+.007*(u>.9),.004,ch=.0012); b.lathe("gilt",[(.001,-.022),(.020,-.018),(.032,-.004),(.035,.006),(.033,.006),(.030,-.003),(.018,-.015),(.001,-.018)],(.012,-.02,.150),(.2,0,1),28)
    return Prop("zun",b,lod,dict(top=(0,0,.20)),**k)
def _pan(b,p,r=.042,lod=0,fl=True,F=None): b.lathe("bronze",[(.001,-.010),(r*.6,-.010),(r*.92,-.004),(r,.014),(r*.96,.0145),(r*.88,-.001),(r*.5,-.005),(.004,-.005),(.003,.006),(.001,.008)],p,n=36); F.append((p[0],p[1],p[2]+.030)) if fl else None; flame(b,np.array(p)+[0,0,.004],.058) if fl else None; f=np.arange(24)/24*6.283; m=np.array([[(r*.80*q*math.cos(a)+p[0],r*.80*q*math.sin(a)+p[1],p[2]+.0035) for a in f] for q in(1.,.5,.02)]); b.add("wine",m,grid(3,24,True),m,.5)
def lamp(arms=7,h=1.15,lod=0,**k):
    """tree lamp of bronze: a stem on a hill foot, curved branches with leaves, oil pans with flames"""
    b=Bag(4,lod); F=[]; b.lathe("bronze",[(.001,0),(.165,0),(.168,.012),(.150,.022),(.120,.045),(.10,.050),(.070,.085),(.050,.092),(.032,.125),(.022,.135),(.0175,.16)],n=56,wob=.012); [b.lathe("bronze",[(.001,.018),(.016,.015),(.022,.006),(.020,-.01)],(math.cos(a)*.128,math.sin(a)*.128,.036),(math.cos(a)*.7,math.sin(a)*.7,1),14,wob=.12) for a in np.arange(8)/8*6.283]
    b.lathe("bronze",[(.0175,.15),(.0165,h*.36),(.026,h*.365),(.030,h*.38),(.026,h*.395),(.015,h*.40),(.014,h*.64),(.024,h*.645),(.027,h*.66),(.022,h*.675),(.013,h*.68),(.012,h*.93),(.020,h*.94),(.024,h*.955),(.012,h*.975),(.008,h-.012)],n=24); _pan(b,(0,0,h),.050,lod,True,F)
    n=arms-1; tiers=[(h*.39,.30,.17,(n+1)//2),(h*.66,.20,.15,n//2)]
    for t,(z,r,up,m) in enumerate(tiers):
        for i in range(m):
            a=i*2*np.pi/m+t*.6+.3; d=np.array([math.cos(a),math.sin(a),0]); u=np.linspace(0,1,26); P=d*(r*(u+.10*np.sin(u*3.14)))[:,None]+Z3*(z-.045*np.sin(u*np.pi)*(1-u)+up*u**2.2)[:,None]; b.pipe("bronze",P,.0075*(1-.3*u)+.002*np.exp(-((u-.5)/.06)**2),k=10); _pan(b,P[-1]+[0,0,.014],.040,lod,True,F)
            for q,s_ in((9,1),(14,-1),(19,1)): e=np.linspace(0,1,9); sd=np.cross(d,Z3); L=P[q]+sd*s_*(.045*np.sin(e*2.6))[:,None]+Z3*(.050*e*(1-.4*e))[:,None]+d*(.02*e)[:,None]; b.pipe("bronze",L,.0042*(1-.75*e)+.0008,k=7); b.lathe("bronze",[(.001,-.005),(.006,-.002),(.006,.003),(.001,.006)],L[-1],(0,0,1),10)
    return Prop("lamp",b,lod,dict(flame=F),**k)
def tablelamp(lod=0,h=.24,**k): b=Bag(5,lod); F=[]; b.lathe("bronze",[(.001,0),(.056,0),(.058,.006),(.040,.016),(.014,.026),(.011,.05),(.019,.06),(.019,.07),(.010,.08),(.009,h-.045),(.016,h-.028),(.014,h-.012),(.001,h-.010)],n=40); _pan(b,(0,0,h),.052,lod,True,F); return Prop("tablelamp",b,lod,dict(flame=F),**k)
def floormat(w=1.9,d=1.25,lod=0,**k):
    """woven mat with a band of dark silk, four bronze weights"""
    b=Bag(6,lod); n,m=(40,26); X,Y=np.meshgrid(np.linspace(-w/2,w/2,n),np.linspace(-d/2,d/2,m),indexing="ij"); z=.008+.003*np.sin(X*7+1)*np.sin(Y*5)+.006*np.clip((np.abs(X)-w/2+.10)/.1,0,1)**2*np.abs(np.sin(Y*4+X)); b.sheet("finemat",np.stack([X,Y,z],-1),thick=.006)
    for a,c,o in((X[:,0],Y[:,0],0),(X[:,-1],Y[:,-1],0),(X[0],Y[0],1),(X[-1],Y[-1],1)): q=np.stack([a,c,np.interp(np.arange(len(a)),np.arange(len(a)),z[:,0] if o==0 and c[0]<0 else z[:,-1] if o==0 else z[0] if a[0]<0 else z[-1])-.0045],1); inw=np.array([0,-np.sign(c[0]),0]) if o==0 else np.array([-np.sign(a[0]),0,0]); b.sweep("silkband",q+inw*.018,np.repeat([inw],len(q),0),np.repeat([Z3],len(q),0),.055,.0095,ch=.003)
    for x in(-1,1):
        for y in(-1,1): b.lathe("bronze",[(.001,.040),(.012,.038),(.020,.030),(.030,.020),(.034,.008),(.034,0),(.001,0)],(x*(w/2-.07),y*(d/2-.07),.012),n=24,wob=.09)
    return Prop("floormat",b,lod,dict(top=(0,0,.012)),**k)
def screen(w=2.6,h=1.25,lod=0,**k):
    """folding screen: a wide leaf and two wings, black lacquer frame, painted silk, gilt corners; opens to -y"""
    b=Bag(7,lod); wg=.72; L=[((-w/2,0),(w/2,0)),((-w/2,0),(-w/2-wg*.42,-wg*.90)),((w/2,0),(w/2+wg*.42,-wg*.90))]
    for i,(p,q) in enumerate(L):
        p,q=np.array([*p,0.]),np.array([*q,0.]); u=un(q-p); l=np.linalg.norm(q-p); o=np.cross(u,Z3); f=.055; b.beams("lacqplain",[p+u*f/2,q-u*f/2,p+Z3*.13,p+Z3*(h-f/2)],[p+u*f/2+Z3*h,q-u*f/2+Z3*h,q+Z3*.13,q+Z3*(h-f/2)],f,.045,up=o,ch=.005); nb=max(int(round(l/.8)),1); [b.beam("lacqredplain",p+u*l*j/nb+Z3*.15,p+u*l*j/nb+Z3*(h-f),.024,.03,up=o) for j in range(1,nb)]; n=12; U,V=np.meshgrid(np.linspace(f,l-f,n),np.linspace(.155,h-f,n),indexing="ij"); b.sheet("screen",p+u*U[...,None]+Z3*V[...,None],thick=.006); 
        for c,sx in((p,1),(q,-1)):
            for z,sz in((h,-1),(.10,1)): [b.beams("gilt",[c+o*g*.0235+Z3*(z+sz*.012),c+u*sx*.012+o*g*.0235+Z3*z],[c+u*sx*.13+o*g*.0235+Z3*(z+sz*.012),c+u*sx*.012+o*g*.0235+Z3*(z+sz*.12)],.022,.003,up=o) for g in(-1,1)]
            b.beam("lacqplain",c-o*.13+u*sx*.03+Z3*.025,c+o*.13+u*sx*.03+Z3*.025,.05,.05)
    return Prop("screen",b,lod,**k)
def brazier(lod=0,**k):
    """bronze fire basin on three legs with glowing charcoal"""
    b=Bag(8,lod); r=.235; b.lathe("bronze",[(.001,.20),(.15,.20),(.20,.225),(r-.01,.29),(r+.022,.300),(r+.022,.310),(r-.014,.309),(.19,.235),(.14,.213),(.001,.212)],n=64)
    for i in range(3): a=i*2.094+.5; d=np.array([math.cos(a),math.sin(a),0]); u=np.linspace(0,1,14); b.pipe("bronze",d*(.165+.045*np.sin(u*3.4)+.02*u)[:,None]+Z3*(.215*(1-u))[:,None],.017*(1-.25*np.sin(u*3.14))+.007*(u>.93),k=12)
    for g in(-1,1): f=np.linspace(0,np.pi,16); b.pipe("bronze",np.stack([.06*np.cos(f),0*f+g*(r+.018),.305+.055*np.sin(f)],1),.0075,k=10)
    q=b.r
    for i in range(95): a=q.random()*6.283; d=.19*math.sqrt(q.random()); s_=q.uniform(.018,.042); A=rot(*q.uniform(0,360,3),t=(d*math.cos(a),d*math.sin(a),.235+.055*(1-(d/.19)**2)*q.random()+.01)); c=Bag(i,2); c.beam("ember",(-s_,0,0),(s_,0,0),s_*q.uniform(.7,1.2),s_*q.uniform(.7,1.1)); b.merge(c,A)
    return Prop("brazier",b,lod,dict(flame=[(0,0,.33)]),**k)
def drum(lod=0,R=.52,**k):
    """great war drum (jiangu): barrel across a post with crouching-beast foot, canopy above; struck side to -y; two sticks as own prop"""
    b=Bag(9,lod); zc=1.42; n=(64,40,20)[lod]; L=.42; u=np.linspace(-1,1,17); b.lathe("lacqred",[(R*(1+.11*(1-q*q)),q*L) for q in u],(0,0,zc),(0,1,0),n); 
    for g in(-1,1):
        rr=np.linspace(.001,R*1.005,14); f=np.arange(n)/n*6.283; y=g*(L+.010-.006*(rr/R)**2); V=np.stack([rr[:,None]*np.cos(f),np.repeat(y[:,None],n,1),zc+rr[:,None]*np.sin(f)],-1); b.add("skin",V,grid(14,n,True) if g<0 else grid(14,n,True)[:,::-1],np.stack([np.repeat(rr[:,None],n,1),np.repeat((f*R)[None],14,0),0*V[...,0]],-1),.5); b.lathe("skin",[(R*1.006,-.008),(R*1.022,.008),(R*1.045,.060),(R*1.040,.064)],(0,g*(L+.008),zc),(0,-g,0),n); m=44; a=np.arange(m)/m*6.283; [b.domes("gilt",np.stack([(R*1.045+.004)*np.cos(a+o),0*a+g*(L-w_),zc+(R*1.045+.004)*np.sin(a+o)],1),np.stack([np.cos(a+o),0*a,np.sin(a+o)],1),.015,.011) for w_,o in((.026,0),(.060,.07))]
    for y in(-.16,.16): b.lathe("lacqplain",[(R*1.10,-.018),(R*1.112,-.016),(R*1.112,.016),(R*1.10,.018)],(0,y,zc),(0,1,0),n)
    b.poles("lacqplain",[(0,0,.16)],[(0,0,zc-R*1.08)],.065,.055); b.poles("lacqplain",[(0,0,zc+R*1.08)],[(0,0,2.55)],.045,.032); [b.lathe("gilt",[(.05,-.03),(.078,-.02),(.082,0),(.078,.02),(.05,.03)],(0,0,z),n=28) for z in(.34,.72,2.10)]
    for a in(0,np.pi/2): d=np.array([math.cos(a),math.sin(a),0]); b.beam("lacqplain",-d*.72+Z3*.09,d*.72+Z3*.09,.17,.14,ch=.02); [b.lathe("gilt",[(.001,.10),(.05,.095),(.085,.06),(.09,.02),(.075,-.03),(.06,-.08)],d*g*.70+Z3*.09,Z3+d*g*.5,18,wob=.10) for g in(-1,1)]
    m=40; f=np.arange(m)/m*6.283; rr=np.linspace(.03,.55,8); V=np.stack([rr[:,None]*np.cos(f)*(1+.02*np.cos(f*10)),rr[:,None]*np.sin(f)*(1+.02*np.cos(f*10)),2.52-.20*(rr[:,None]/.55)**1.6+0*f],-1); b.add("silkred",V,grid(8,m,True)[:,::-1],V*1.,.5); h=np.linspace(0,1,8); V=np.stack([(.55+.02*h[:,None]*np.cos(f*20))*np.cos(f)*(1+.02*np.cos(f*10)),(.55+.02*h[:,None]*np.cos(f*20))*np.sin(f)*(1+.02*np.cos(f*10)),2.32-.16*h[:,None]+0*f],-1); b.add("silkred",V,grid(8,m,True)[:,::-1],np.stack([np.repeat((f*.55)[None],8,0),np.repeat((h*.16)[:,None],m,1),0*V[...,0]],-1),.5); b.lathe("gilt",[(.001,.13),(.02,.11),(.035,.07),(.02,.03),(.045,.0)],(0,0,2.53),n=20)
    return Prop("drum",b,lod,dict(face=(0,-L-.01,zc),back=(0,L+.01,zc)),**k)
def drumstick(lod=0,**k): b=Bag(10,lod); b.poles("round",[(0,0,-.12)],[(0,0,.27)],.0125,.011,rings=4); b.lathe("silkred",[(.012,.25),(.030,.262),(.036,.29),(.030,.318),(.012,.330),(.001,.332)],n=22,wob=.03); return Prop("drumstick",b,lod,dict(tip=(0,0,.30)),**k)
# ------------------------------------------------ weapons for the hand: blade +z
def sword(lod=0,L=.86,scabbard=False,**k):
    """jian: two edges along +-x, flat side to y; grip 17 cm round the origin; jade guard and pommel.  scabbard=True -> (sword,scabbard) as two props with the same origin"""
    b=Bag(11,lod); n=40; u=np.linspace(0,1,n); w=.0185*(1-.22*u)*np.where(u>.93,np.sqrt(np.clip(1-((u-.93)/.07)**1.7,0,1)),1)+.0004; t=.0042*(1-.35*u)*(w/.0185)**.3; z=.095+u*L; V=np.stack([np.stack([w,0*u,z],1),np.stack([w*.42,t,z],1),np.stack([0*u,t*1.12,z],1),np.stack([-w*.42,t,z],1),np.stack([-w,0*u,z],1),np.stack([-w*.42,-t,z],1),np.stack([0*u,-t*1.12,z],1),np.stack([w*.42,-t,z],1)],1)
    for j in range(8): q=V[:,[j,(j+1)%8]]; b.add("blade",q,grid(n,2),np.stack([np.repeat(z[:,None],2,1),q[...,0],q[...,1]],-1),.5,1. if j in(0,3,4,7) else 0.)
    b.beams("jade",[(-.027,0,.0885)],[(.027,0,.0885)],.021,.016,up=(0,0,1),ch=.004); b.pipe("lacqplain",np.stack([0*u,0*u,-.083+u*.164],1),.0118+.0012*np.sin(u*9.4),k=16); [b.pipe("cord",np.stack([.0130*np.cos(a),.0130*np.sin(a),z0+a/6.283*.0042],1),.0022,k=6) for z0 in(-.077,) for a in [np.linspace(0,36*6.283,900)]]; [b.lathe("gilt",[(.0125,-.004),(.0150,-.002),(.0150,.002),(.0125,.004)],(0,0,z),n=24) for z in(-.030,.030)]; b.lathe("jade",[(.001,-.006),(.018,-.006),(.022,-.003),(.022,.004),(.012,.008)],(0,0,-.092),n=32)
    f=np.linspace(0,1,20); b.pipe("silkred",np.stack([.004*np.sin(f*5),.003*np.sin(f*4),-.098-f*.16],1),.0022,k=6); r=b.r; m=60; a=r.random(m)*6.283; P0=np.stack([.003*np.cos(a)-.004,.003*np.sin(a),0*a-.255],1); b.poles("tassel",P0,P0+np.stack([.010*np.cos(a)*r.random(m),.010*np.sin(a)*r.random(m),0*a-.10],1),.0009,.0006,k=4)
    A=Prop("sword",b,lod,dict(tip=(0,0,.095+L),base=(0,0,.10)),**k)
    if not scabbard: return A
    c=Bag(12,lod); m=24; a=np.arange(m)/m*6.283; z=np.linspace(.098,.098+L+.02,20); q=np.linspace(0,1,20); V=np.stack([(.0245*(1-.16*q))[:,None]*np.sign(np.cos(a))*np.abs(np.cos(a))**.75,(.0100*(1-.1*q))[:,None]*np.sign(np.sin(a))*np.abs(np.sin(a))**.85,np.repeat(z[:,None],m,1)],-1); c.add("lacq",V,grid(20,m,True)[:,::-1],V,.5)
    for z0,h in((.098,.035),(.098+L-.03,.055)): V=np.stack([.0262*(1 if z0<.3 else .86)*np.sign(np.cos(a))*np.abs(np.cos(a))**.75,.0116*(1 if z0<.3 else .93)*np.sign(np.sin(a))*np.abs(np.sin(a))**.85],1); V=np.stack([np.c_[V*.94,0*a+z0-.0005],np.c_[V,0*a+z0],np.c_[V,0*a+z0+h],np.c_[V*.02,0*a+z0+h+.002]]) if z0>.3 else np.stack([np.c_[V*.5,0*a+z0],np.c_[V,0*a+z0],np.c_[V,0*a+z0+h],np.c_[V*.9,0*a+z0+h+.001]]); c.add("jade" if z0>.3 else "gilt",V,grid(4,m,True)[:,::-1],V,.5)
    zz=np.linspace(.20,.33,12); yy=.012+.014*np.sin(np.linspace(0,1,12)*np.pi)**.45; c.sweep("jade",np.stack([0*zz,yy,zz],1),np.repeat([[1.,0,0]],12,0),np.repeat([[0,1.,0]],12,0),.023,.005,ch=.0015); return A,Prop("scabbard",c,lod,dict(slide=(0,.02,.265),mouth=(0,0,.098)),**k)
def dao(lod=0,L=.80,**k):
    """ring-pommel sabre: single edge to +x, straight back to -x"""
    b=Bag(13,lod); n=36; u=np.linspace(0,1,n); w=.030*(1-.10*u); e=np.where(u>.94,1-((u-.94)/.06)**1.5,1.); z=.085+u*L; xb=-.013+0*u; xe=xb+w*e+.0004; t=.0042*(1-.3*u); V=np.stack([np.stack([xe,0*u,z],1),np.stack([xb+(xe-xb)*.72,t*.62,z],1),np.stack([xb,t,z],1),np.stack([xb,-t,z],1),np.stack([xb+(xe-xb)*.72,-t*.62,z],1)],1)
    for j in range(5): q=V[:,[j,(j+1)%5]]; b.add("blade",q,grid(n,2),np.stack([np.repeat(z[:,None],2,1),q[...,0],q[...,1]],-1),.5,1. if j in(0,4) else 0.)
    b.beams("bronze",[(-.022,0,.080)],[(.024,0,.080)],.022,.010,up=(0,0,1),ch=.003); b.pipe("lacqplain",np.stack([0*u,0*u,-.085+u*.160],1),.0125,k=14); a=np.linspace(0,30*6.283,760); b.pipe("cord",np.stack([.0142*np.cos(a),.0142*np.sin(a),-.078+a/6.283*.0050],1),.0026,k=6); f=np.arange(40)/40*6.283; b.pipe("bronze",np.stack([.030*np.cos(f),0*f,-.113+.024*np.sin(f)],1),.0052*(1+.15*np.cos(f*2)),wrap=True,k=12); return Prop("dao",b,lod,dict(tip=(0,0,.085+L)),**k)
def shuo(lod=0,L=4.0,grip=1.45,**k):
    """Cao's long lance: origin where the hand holds it, `grip` metres above the butt; head +z, edges +-x"""
    b=Bag(14,lod); z0=-grip; z1=L-grip-.52; b.poles("lacqplain",[(0,0,z0)],[(0,0,z1+.10)],.0175,.0150,rings=10,k=16,wob=.006); a=np.linspace(0,58*6.283,1500); b.pipe("cord",np.stack([.0182*np.cos(a),.0182*np.sin(a),-.30+a/6.283*.0104],1),.0032,k=5); b.lathe("bronze",[(.001,-.10),(.006,-.09),(.016,-.02),(.021,.0),(.021,.07),(.018,.075)],(0,0,z0),n=20)
    u=np.linspace(0,1,36); w=np.interp(u,[0,.06,.14,.30,.85,1.],[.010,.011,.026,.027,.016,.0005]); t=np.interp(u,[0,.1,.5,1],[.010,.008,.0055,.0006]); z=z1+.06+u*.50; V=np.stack([np.stack([w,0*u,z],1),np.stack([0*u,t,z],1),np.stack([-w,0*u,z],1),np.stack([0*u,-t,z],1)],1); [b.add("blade",V[:,[j,(j+1)%4]],grid(36,2),np.stack([np.repeat(z[:,None],2,1),V[:,[j,(j+1)%4],0],V[:,[j,(j+1)%4],1]],-1),.5,0.) for j in range(4)]; b.lathe("gilt",[(.0155,-.11),(.021,-.10),(.019,-.02),(.024,.0),(.024,.02),(.014,.035),(.011,.07)],(0,0,z1+.05),n=24)
    r=b.r; m=420 if lod<1 else 120; a=r.random(m)*6.283; o=np.stack([np.cos(a),np.sin(a),0*a],1); 
    for i in range(m): h=np.linspace(0,1,6); q=.17*r.uniform(.75,1.1); b.pipe("tassel",o[i]*(.019+.030*np.sin(h*1.9)*r.uniform(.6,1.1))[:,None]+Z3*(z1-.03-h*q)[:,None]+r.normal(0,.003,3)*h[:,None],.0011*(1-.5*h),k=3)
    return Prop("shuo",b,lod,dict(tip=(0,0,z1+.56),butt=(0,0,z0-.10),tassel=(0,0,z1-.03)),**k)
def hammer(lod=0,**k): b=Bag(15,lod); b.poles("round",[(0,0,-.30)],[(0,0,.36)],.0165,.0145,rings=5,wob=.003); b.beam("iron",(-.085,0,.355),(.085,0,.355),.062,.062,ch=.010); b.lathe("iron",[(.030,-.008),(.037,-.004),(.037,.006),(.001,.009)],(.085,0,.355),(1,0,0),20); return Prop("hammer",b,lod,dict(face=(.094,0,.355)),**k)
def helmet(lod=0,gold=False,side="cao",**k):
    """iron helmet of laced plates: origin in the middle of the brow band ring (head 19.5 x 16.5 cm, front -y), neck guard of scales, plume tube"""
    b=Bag(16,lod); ax,ay=.096,.113; T="copperlam" if gold else "lam"; rows=5; fp=lambda a,h:np.array([ax*math.cos(h)**.72*math.sin(a),-ay*math.cos(h)**.72*math.cos(a)+.004,.150*math.sin(h)**.95])
    for j in range(rows):
        h0,h1=j/rows*1.32-.02,(j+1)/rows*1.32+.07; n=max(int(26*math.cos((h0+h1)/2)**.8),7)
        for i in range(n):
            a=(i+.5*(j%2))*2*np.pi/n; da=np.pi/n*1.16; U=np.linspace(-1,1,5); V=np.linspace(0,1,5); X=np.array([[fp(a+da*u,min(h0+(h1-h0)*v,1.5)) for u in U] for v in V]); c=X.mean((0,1)); o=un(c*[1/ax**2,1/ay**2,1/.15**2]); off=.0022+(1-V)[:,None,None]*.0030+.0012*(1-U[None,:,None]**2)+(.0009 if i%2 else 0); b.sheet(T,X+o*off,thick=.0014 if lod<2 else 0); lod<2 and b.domes("silkband" if not gold else "silkred",[X[1,1]+o*.0065,X[1,3]+o*.0065],o,.0022,.0016)
    b.lathe("gilt",[(.030,-.004),(.033,.002),(.026,.010),(.010,.016),(.0075,.05),(.0095,.055),(.006,.06)],(0,.004,.148),n=24); f=np.arange(64)/64*6.283; L=np.stack([(ax+.006)*np.sin(f),-(ay+.006)*np.cos(f)+.004,0*f+.006+.010*np.exp(-((f-np.pi)/2.9)**8)*0],1); b.pipe("gilt" if gold else "iron",L,np.stack([np.full(64,1.)]*8,1)*np.array([.0032,.006,.0095,.006,.0032,.006,.0095,.006]),k=8,wrap=True)
    P=np.array([fp(a,.03) for a in np.linspace(-.5,.5,11)]); b.sheet("gilt",np.stack([P*[1.05,1.05,1]+[0,-.004,-.002],P*[1.06,1.06,1]+np.stack([0*P[:,0],0*P[:,0]-.004,.050*(1-(np.linspace(-1,1,11))**2)],1)],1),thick=.003)
    for j in range(5):          # curtain of scales round the neck, open at the face
        z=-.012-j*.030; R_=1.04+.10*(j/4)**1.2; n=30; A=np.linspace(.92+.02*j,2*np.pi-.92-.02*j,n)
        for i,a in enumerate(A): c=np.array([ax*R_*math.sin(a),-ay*R_*math.cos(a)+.004+.006*j,z]); o=un(c*[1,1,0]+[0,.0,.0]); t=np.cross(Z3,o); U,V=np.meshgrid(np.linspace(-1,1,5),np.linspace(-1,1,5),indexing="ij"); X=c+t*(U*.0128)[...,None]+Z3*(-V*.021)[...,None]+o*(.0015+.0025*V+.0015*(1-U**2)+(.0008 if i%2 else 0))[...,None]; b.sheet(T,X,thick=.0013 if lod<2 else 0,flip=True)
    a=np.linspace(.90,2*np.pi-.90,60); b.pipe("silkred",np.stack([ax*1.16*np.sin(a),-ay*1.16*np.cos(a)+.030,0*a-.155],1),.0042,k=8)
    r=b.r; m=520 if lod<1 else 90; q=r.random(m)*6.283
    for i in range(m): h=np.linspace(0,1,9); d=np.array([math.cos(q[i]),math.sin(q[i]),0]); l=r.uniform(.7,1.05); P=np.array([0,.004,.205])+d*(.004+.040*np.sin(h*2.6)*r.uniform(.4,1.1))[:,None]+Z3*(.055*np.sin(h*2.3)-.13*h**2*l)[:,None]+np.array([0,.075,0])*(h**1.5*l)[:,None]; b.pipe("tassel",P,.0011*(1-.5*h),k=3)
    return Prop("helmet",b,lod,dict(top=(0,0,.15),plume=(0,.004,.205)),**k)
# ------------------------------------------------ feathers
def _feathers(name,P0,D,Nn,L,W,mat,root,coll,tip=.16,nb=170,rad=.00034,seed=0,tipk=1.,bend=.05):
    """flat feathers as curves: quill and barbs. P0 (n,3) foot, D direction, Nn normal, L length, W half width"""
    from bk import curves,mesh; import bpy; r=np.random.default_rng(seed); X=[];T=[];Vv=[];Q=[]; n=len(P0); D=un(D); Nn=un(Nn); S=np.cross(D,Nn)
    for i in range(n):
        u=np.linspace(0,1,24); c=P0[i]+D[i]*(u*L[i])[:,None]+Nn[i]*(bend*L[i]*u**2)[:,None]+S[i]*(.03*L[i]*np.sin(u*2)*r.normal())[:,None]; Q.append(c); t=np.sort(r.uniform(.17,.995,nb)); split=r.uniform(.3,.95,2)
        for s_ in(-1,1):          # every barb runs from the quill to a point of the outline, so the end closes round
            m=8; v=np.linspace(0,1,m); q=t+np.minimum((1.004-t)*.62,.115); gap=np.sum([np.exp(-((t-k_)/.012)**2)*.5 for k_ in split],0) if s_>0 else 0*t; w_=W[i]*np.clip((q-.20)/.22,0,1)**.6*np.sqrt(np.clip(1-np.clip((q-.60)/.404,0,1)**2.5,0,1)); base=np.stack([np.interp(t,u,c[:,k]) for k in range(3)],1); fw=(q-t)*L[i]*(1+.05*r.normal(0,1,nb)*(r.random(nb)<.08)); P=base[:,None]+D[i]*(fw[:,None]*v**1.25)[...,None]+S[i]*s_*(w_[:,None]*(v*(1.22-.22*v)))[...,None]+Nn[i]*(-.06*w_[:,None]*v**2+.00012*r.normal(0,1,nb)[:,None]*v)[...,None]+D[i]*(gap*.005)[:,None,None]*v[None,:,None]; X.append(P); T.append(np.clip((q-(1-tip))/.04,0,1)*tipk); Vv.append(np.full(nb,r.random())*.6+.4*r.random(nb))
    X=np.concatenate(X); m=X.shape[1]; o=curves(name+".barbs",X,np.repeat((rad*np.linspace(1.15,.55,m))[None],len(X),0),mat,dict(tip=np.concatenate(T),var=np.concatenate(Vv))); o.parent=root; return o,np.array(Q)
def fan(lod=0,n=15,**k):
    """Zhuge Liang's fan of crane feathers: grip at the origin (11 cm), fan spreads to +z, its face to +-y"""
    b=Bag(17,lod); u=np.linspace(0,1,20); b.pipe("lacqplain",np.stack([0*u,0*u,-.075+u*.15],1),.0082+.0016*np.sin(u*6.2)**2,k=16); b.lathe("jade",[(.001,-.012),(.009,-.010),(.011,-.002),(.008,.004)],(0,0,-.078),n=24); w=np.linspace(-1,1,26); X=np.stack([np.stack([w*.046*(1-.0*w**2),0*w+g*.0065,.072+.030*np.sqrt(np.maximum(1-w**2,0))+.014*(1-w**2)*0],1) for g in(-1,1)],1); V=np.concatenate([np.stack([w*.046,0*w-.0065,.072-.018*(1-np.abs(w)**3)],1)[:,None],X[:,:1],X[:,1:],np.stack([w*.046,0*w+.0065,.072-.018*(1-np.abs(w)**3)],1)[:,None]],1); b.sheet("lacq",V,flip=True); b.pipe("gilt",np.stack([w*.0465,0*w,.073+.0305*np.sqrt(np.maximum(1-w**2,0))],1),.0026,k=8); [b.pipe("cord",np.stack([w*(.046-.004*i)*.99,0*w+g*.0072,.066+.007*i+.02*np.sqrt(np.maximum(1-w**2,0))],1),.0011,k=5) for i in range(3) for g in(-1,1)]
    a=np.linspace(-58,58,n); a=np.radians(a); D=np.stack([np.sin(a),0*a,np.cos(a)],1); P0=np.stack([.030*np.sin(a),.0035*((np.arange(n)%2)*2-1)*1.,.070+.018*np.cos(a)],1); N=np.stack([0*a+.06*np.sin(a*3),0*a+1,0*a],1); L=.285*(1-.16*(np.abs(a)/a.max())**2); p=Prop("fan",b,lod,dict(top=(0,0,.37)),**k); F=Bag(18,lod); o,Q=_feathers("fan",P0,D,N,L,np.full(n,.030),p.M("feather"),p.root,p.coll,tip=.13,nb=(620,260,80)[lod],rad=(.00027,.0005,.0013)[lod],bend=.03)
    for q in Q: F.pipe("quill",q,.0014*np.linspace(1,.18,len(q)),k=7)
    f=np.linspace(0,1,24); F.pipe("silkred",np.stack([.006*np.sin(f*4),0*f,-.088-.10*f],1),.0016,k=6); m=70; r=F.r; q=r.random(m)*6.283; e=np.stack([.003*np.cos(q)-.0045,.003*np.sin(q),0*q-.186],1); F.poles("tassel",e,e+np.stack([.009*np.cos(q)*r.random(m),.009*np.sin(q)*r.random(m),0*q-.085],1),.0008,.0005,k=4); p.objs+=F.make("fan2",p.M,p.coll,p.root)+[o]; return p
def cockpole(lod=0,L=4.2,**k):
    """long pole with a bunch of cock feathers that shows the wind; origin at the foot"""
    b=Bag(19,lod); b.poles("lacqplain",[(0,0,0)],[(0,0,L)],.019,.012,rings=10,wob=.012); b.lathe("gilt",[(.012,-.03),(.020,-.02),(.022,.0),(.014,.02),(.001,.03)],(0,0,L),n=18); p=Prop("cockpole",b,lod,dict(top=(0,0,L)),**k); n=26; r=np.random.default_rng(3); a=r.random(n)*6.283; d=np.stack([np.cos(a),np.sin(a),r.uniform(-.1,1.3,n)],1); N=un(np.cross(np.cross(d,Z3),d)); o,Q=_feathers("cock",np.stack([0*a,0*a,0*a+L-.005],1)+d*.01,d,-N,r.uniform(.24,.42,n),np.full(n,.021),p.M("cock"),p.root,p.coll,tip=.45,nb=(620,240,60)[lod],rad=(.0004,.0008,.0016)[lod],bend=.35); p.objs.append(o); return p
def starpole(lod=0,L=4.4,silk=True,**k):
    """pole with a cross stick for the seven-star silk; at['silk'] = left and right end of the stick; silk=True hangs a still banner"""
    b=Bag(20,lod); b.poles("lacqplain",[(0,0,0)],[(0,0,L)],.022,.015,rings=10,wob=.01); b.poles("lacqredplain",[(-.34,-.03,L-.14)],[(.34,-.03,L-.14)],.0115); b.lathe("gilt",[(.014,-.03),(.03,-.01),(.032,.01),(.012,.05),(.001,.13)],(0,0,L),n=20); [b.lathe("gilt",[(.012,-.012),(.016,0),(.012,.012),(.001,.016)],(g*.34,-.03,L-.14),(g,0,0),14) for g in(-1,1)]; a=np.linspace(0,5*6.283,80); b.rope(np.stack([.020*np.cos(a),-.015+.024*np.sin(a),L-.165+a/31.4*.05],1),.006)
    if silk:
        n,m=60,26; U,V=np.meshgrid(np.linspace(0,1,n),np.linspace(-1,1,m),indexing="ij"); X=np.stack([V*.29*(1-.05*U),-.045+.018*np.sin(V*6+U*3)*U+.02*np.sin(U*5)*U,L-.15-U*1.75],-1); b.sheet("silkband",X,thick=.0008); S=[(-.55,.16),(-.18,.24),(.10,.34),(.30,.47),(.12,.60),(.42,.72),(.62,.58)]; W=[np.array([x*.29,-.0485+.018*np.sin(x*6+u*3)*u+.02*np.sin(u*5)*u,L-.15-u*1.75]) for x,u in S]
        for c in W: [b.lathe("silkgold",[(.026,0),(.024,.0012),(.001,.0014)],c+[0,g,0],(0,1 if g>0 else -1,0),20) for g in(-.0012,.0075)]
        [b.pipe("silkgold",np.linspace(a_,c_,8)+[0,.0,0],.0020,k=6) for a_,c_ in zip(W,W[1:])]; b.pipe("silkgold",np.linspace(W[3],W[6],8),.0020,k=6)
    return Prop("starpole",b,lod,dict(top=(0,0,L),silk=[(-.30,-.045,L-.15),(.30,-.045,L-.15)]),**k)
# ------------------------------------------------ for the altar and the tables
def censer(lod=0,**k):
    """boshan censer: a hill of peaks with holes over a cup, slender stem, dish; smoke leaves at at['smoke']"""
    b=Bag(21,lod); b.lathe("bronze",[(.001,.004),(.075,.004),(.088,.016),(.090,.016),(.078,0),(.001,0)],n=56); b.lathe("bronze",[(.040,.005),(.034,.012),(.013,.022),(.010,.034),(.017,.044),(.018,.050),(.010,.060),(.009,.078),(.020,.090),(.044,.103),(.057,.122),(.060,.140),(.063,.141),(.063,.147),(.058,.148)],n=56); n,m=(120,44) if lod<1 else (60,22); f=np.arange(n)/n*6.283; u=np.linspace(0,1,m); r=np.random.default_rng(8); pk=[(r.random()*6.283,r.uniform(.08,.82),r.uniform(.16,.30),r.uniform(.4,1.)) for _ in range(46)]; A,U=np.meshgrid(f,u); base=.060*np.cos(U*1.45)**.75; H=np.zeros_like(A)
    for a,h,w,k_ in pk: d=np.abs((A-a+np.pi)%(2*np.pi)-np.pi)*np.cos(h*1.4); H=np.maximum(H,k_*np.clip(1-np.hypot(d/w,(U-h)/(w*.62)*np.where(U>h,1.6,.75)),0,1)**.8)
    R_=base*(1+.0*H)+.0125*H; z=.148+.092*np.sin(U*1.45)+.012*H; V=np.stack([R_*np.cos(A),R_*np.sin(A),z],-1); b.add("bronze",V,grid(m,n,True),V,.5); b.domes("ink",np.stack([.057*np.cos(a)*np.cos(h*1.45)**.75,.057*np.sin(a)*np.cos(h*1.45)**.75,.150+.092*np.sin(h*1.45)],1) if 0 else np.array([[.0600*math.cos(a+.25)*math.cos(h*1.45)**.75,.0600*math.sin(a+.25)*math.cos(h*1.45)**.75,.149+.092*math.sin(h*1.45)] for a,h,w,_ in pk[:16]]),np.array([[math.cos(a+.25),math.sin(a+.25),.4] for a,*_ in pk[:16]]),.0048,.0012); return Prop("censer",b,lod,dict(smoke=(0,0,.250)),**k)
def bowl(lod=0,r=.13,h=.075,mat="bronze",water=True,**k):
    """bowl with clear water, surface at at['water']"""
    b=Bag(22,lod); b.lathe(mat,[(.001,.006),(r*.38,.006),(r*.40,0),(r*.46,0),(r*.48,.010),(r*.72,h*.34),(r*.94,h*.78),(r,h),(r*.985,h+.0015),(r*.955,h*.97),(r*.90,h*.76),(r*.68,h*.37),(r*.40,.014),(.001,.012)],n=80,wob=.004)
    if water: m=72; f=np.arange(m)/m*6.283; q=np.linspace(1,.002,12); V=np.stack([q[:,None]*r*.915*np.cos(f),q[:,None]*r*.915*np.sin(f),0*f+h*.80+0*q[:,None]],-1); b.add("water",V,grid(12,m,True),V,.5)
    return Prop("bowl",b,lod,dict(water=(0,0,h*.80)),**k)
def slips(lod=0,n=26,**k):
    """bamboo book, half unrolled, with brush lines"""
    b=Bag(23,lod); w=.0105; P=[]; x=-n*w*.5; 
    for i in range(n): P.append((x+i*w,.0025,0.))
    a=0; c=np.array([x+n*w+.004,.017]); 
    for i in range(20): a=i*w/(.0145-.00035*i); rr=.0145-.00035*i; P.append((c[0]+rr*math.sin(a),c[1]-rr*math.cos(a),a))
    r=b.r
    for i,(px,pz,a) in enumerate(P):
        M=np.array([math.cos(a),0,math.sin(a)]); N=np.array([-math.sin(a),0,math.cos(a)]); o=np.array([px,r.normal(0,.0012),pz]); b.beam("slip",o-[0,.118,0],o+[0,.118,0],w-.0009,.0022,up=N,ch=.0005)
        if i<n: y=.100; 
        while i<n and y>-.100: k_=r.integers(3,7); [b.beam("ink",o+[q*.0026,y+r.uniform(-.003,.003),.00135],o+[q*.0026+r.normal(0,.0016),y+r.uniform(-.0045,.0045),.00135],.0008,.0002) for q in r.uniform(-1,1,k_)]; y-=.0125
    Q=np.array(P); [b.pipe("cord",np.stack([Q[:,0]-np.sin(Q[:,2])*.0016,0*Q[:,0]+y,Q[:,1]+np.cos(Q[:,2])*.0016],1),.0008,k=5) for y in(-.075,0.,.075)]; return Prop("slips",b,lod,**k)
def incense_table(lod=0,w=1.5,d=.62,h=.82,**k):
    """high altar table with a cloth border, red and black"""
    b=Bag(24,lod); b.beam("lacq",(-w/2,0,h-.022),(w/2,0,h-.022),d,.044,ch=.008); [b.beams("lacqplain",[(x,y,0) for x in(-w/2+.10,w/2-.10) for y in(-d/2+.07,d/2-.07)],[(x,y,h-.04) for x in(-w/2+.10,w/2-.10) for y in(-d/2+.07,d/2-.07)],.062,.062,up=(1,0,0))]; [b.beam("lacqredplain",(-w/2+.10,g*(d/2-.07),z),(w/2-.10,g*(d/2-.07),z),.03,.07) for g in(-1,1) for z in(h-.09,.14)]; [b.beam("lacqredplain",(g*(w/2-.10),-d/2+.07,z),(g*(w/2-.10),d/2-.07,z),.03,.06) for g in(-1,1) for z in(h-.09,.14)]
    n,m=90,22; U,V=np.meshgrid(np.linspace(-1,1,n),np.linspace(0,1,m),indexing="ij"); X=np.stack([U*(w/2-.02),-d/2-.008-.018*V*(1+np.sin(U*26+.8*np.sin(U*7)))*.9,h-.004-V*(.42+.02*np.cos(U*9))],-1); b.sheet("silkgold",X,thick=.0012,flip=True); b.sheet("silkred",X[:,-5:]+[0,-.0015,-.002],thick=.0012,flip=True); Y=np.stack([np.repeat(np.linspace(-w/2+.02,w/2-.02,n)[:,None],6,1),np.repeat(np.linspace(-d/2-.008,-d/2+.30,6)[None],n,0),np.full((n,6),h+.0015)],-1); b.sheet("silkgold",Y,thick=.0012); return Prop("incense_table",b,lod,dict(top=(0,0,h+.002)),**k)
ALL=dict(table=table,earcup=earcup,zun=zun,lamp=lamp,tablelamp=tablelamp,floormat=floormat,screen=screen,brazier=brazier,drum=drum,drumstick=drumstick,sword=sword,dao=dao,shuo=shuo,hammer=hammer,helmet=helmet,fan=fan,cockpole=cockpole,starpole=starpole,censer=censer,bowl=bowl,slips=slips,incense_table=incense_table)
