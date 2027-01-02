"""land.py : banks, reeds, hills, the red cliff. Everything in metres of the scene (z=0 water).
Bank(side=+1 north/-1 south, y=shore line, x=(a,b), lit by the state)  Hills(y..)  Reeds(...)  Cliff(at,rot,L,H)  Trees"""
import bpy,math,numpy as np; from bk import *; from mathutils import Matrix,Vector
class NS:
    def __init__(s,seed): r=np.random.default_rng(seed); s.p=r.permutation(512); a=r.uniform(0,2*np.pi,512); s.g=np.stack([np.cos(a),np.sin(a)],1)
    def __call__(s,x,y):
        i,j=np.floor(x).astype(int),np.floor(y).astype(int); u,v=x-i,y-j; h=lambda a,b:s.g[(s.p[(a&511)]+b*57)&511]; f=lambda t:t**3*(t*(6*t-15)+10); d=lambda a,b:(h(i+a,j+b)*np.stack([u-a,v-b],-1)).sum(-1); U,V=f(u),f(v); return ((d(0,0)*(1-U)+d(1,0)*U)*(1-V)+(d(0,1)*(1-U)+d(1,1)*U)*V)*1.5
    def fbm(s,x,y,o=6,g=.5,ridge=False):
        a=1.;r=0.;n=0.
        for k in range(o): q=s(x*2**k+17.3*k,y*2**k-9.1*k); q=(1-2*np.abs(q)) if ridge else q; r=r+a*q; n+=a; a*=g
        return r/n
def near_grid(x0,x1,n,cx,k=3.):          # finer towards cx
    u=np.linspace(-1,1,n); s=np.sinh(u*k)/np.sinh(k); return np.where(s<0,cx+s*(cx-x0),cx+s*(x1-cx))
def earth_mat():
    m=bpy.data.materials.get("earth")
    if m: return m
    m=Mat("earth",Roughness=.92,Specular_IOR_Level=.25); P=m.n("NewGeometry",0); Nz=m.n("SeparateXYZ",2,i_Vector=m.n("NewGeometry",1)); z=m.n("SeparateXYZ",2,i_Vector=P); a=m.noise(P,.11,7.,.62); b=m.noise(P,1.7,6.,.6); mud=m.mix(b,(.050,.036,.024),(.105,.078,.050)); gr=m.mix(b,(.045,.040,.016),(.135,.110,.048)); c=m.mix(m.ramp(m.ma("ADD",m.ma("MULTIPLY",a,1.6),m.ma("MULTIPLY",z,.10)),.75,1.15),mud,gr); c=m.mix(m.ramp(Nz,.80,.62),c,(.085,.055,.036)); wet=m.ramp(z,.75,.10); c=m.mix(wet,c,m.mix(1.,c,(.36,.36,.38),"MULTIPLY")); m.set("Base Color",c); m.set("Roughness",m.ma("SUBTRACT",.94,m.ma("MULTIPLY",wet,.62))); m.set("Normal",m.bump(m.ma("ADD",m.ma("MULTIPLY",b,.16),m.ma("MULTIPLY",m.noise(P,11.,5.),.035)),1.)); return m.m
class Bank:
    """side +1: land to the north of y ; shore bends ; z(x,y) gives the ground"""
    def __init__(s,side=1,y=0.,x=(-1500,1500),depth=900.,cx=0.,rise=9.,seed=5,steep=.16,wander=9.,n=(700,360),flat=None):
        s.sd,s.y,s.rise,s.N,s.steep,s.wd,s.flat=side,y,rise,NS(seed),steep,wander,flat; X=near_grid(x[0],x[1],n[0],cx,3.2); u=np.linspace(0,1,n[1]); D=-14+(depth+14)*(np.sinh(u*4.6)/np.sinh(4.6)); XX,DD=np.meshgrid(X,D,indexing="ij"); YY=s.shore(XX)+side*DD; Z=s.z(XX,YY); F=grid(*n); F=F if side<0 else F[:,::-1]; s.o=mesh("bank",np.stack([XX,YY,Z],-1).reshape(-1,3),F,earth_mat())
    def shore(s,x): x=np.asarray(x,float); return s.y+s.wd*(s.N.fbm(x/130,0*x+3.3,4)+.25*s.N.fbm(x/17,0*x+8.1,3))
    def z(s,x,y):
        x,y=np.asarray(x,float),np.asarray(y,float); d=(y-s.shore(x))*s.sd; b=np.where(d<0,d*.13,0.); up=s.rise*(1-np.exp(-np.maximum(d,0)*s.steep/s.rise*1.3)); k=S_(d/22.); h=b+up*(.72+.5*s.N.fbm(x/60,y/60,4))+k*.9*s.N.fbm(x/9,y/9,5)+.11*s.N.fbm(x/1.7,y/1.7,4)+S_((d-120)/700.)*55*(.55+.9*s.N.fbm(x/420,y/420,5))
        if s.flat: fx,fy,r,zz=s.flat; q=S_((np.hypot(x-fx,y-fy)-r)/(r*.7)); h=h*q+zz*(1-q)
        return h
def rib(P,w,up=(0,0,1.)):          # a leaf: two rows of points along a line
    T=un(np.gradient(P,axis=0)); S=un(np.cross(T,np.array(up)+1e-3)); return np.stack([P-S*w[:,None],P+S*w[:,None]],1).reshape(-1,3)
def clump(seed,n=26,h=3.0,lean=(.22,.1),wet=0):
    """a tuft of reeds of winter: stalks, long leaves bent by the wind, silver plumes -> mesh data with three materials"""
    r=np.random.default_rng(seed); V=[];F=[];M=[];k=0
    def add(P,f,m): nonlocal k; V.append(P); F.append(f+k); M.append(np.full(len(f),m)); k+=len(P)
    for i in range(n):
        b=np.r_[r.normal(0,.30,2),0]; H=h*r.uniform(.62,1.08); l=np.array([lean[0]+r.normal(0,.07),lean[1]+r.normal(0,.07),0]); t=np.linspace(0,1,7)[:,None]; P=b+np.array([0,0,1.])*H*t+l*H*.55*t**2.2; w=np.linspace(.0065,.003,7); add(rib(P,w,(r.normal(),r.normal(),.0)),grid(7,2),0)
        for q in range(r.integers(4,7)):          # leaves
            u=r.uniform(.15,.85); p=b+np.array([0,0,1.])*H*u+l*H*.55*u**2.2; a=r.uniform(0,6.28); L=r.uniform(.45,.9); s=np.linspace(0,1,6)[:,None]; d=np.array([math.cos(a)*.55+lean[0]*1.9,math.sin(a)*.55+lean[1]*1.9,0]); Q=p+np.array([0,0,1.])*L*(.75*s-.95*s**2.2)+d*L*s; add(rib(Q,.013*np.sin(np.linspace(.35,np.pi*.995,6))),grid(6,2),1)
        if r.random()<.62:          # plume
            e=P[-1]; dr=un(P[-1]-P[-2])
            for q in range(15): u=q/15; a=r.uniform(0,6.28); s=np.linspace(0,1,4)[:,None]; L=.20*(1-u*.55); d=np.array([math.cos(a)*.28+lean[0]*2.4,math.sin(a)*.28+lean[1]*2.4,.45]); Q=e+dr*u*.26+un(d)*L*s-np.array([0,0,.10])*s**2; add(rib(Q,np.array([.004,.015,.013,.001])),grid(4,2),2)
    return np.concatenate(V),np.concatenate(F),np.concatenate(M)
def reed_mats():
    if bpy.data.materials.get("reed stalk"): return [bpy.data.materials[n] for n in("reed stalk","reed leaf","reed plume")]
    o=[]
    for n,a,b,tr in(("reed stalk",(.17,.12,.055),(.28,.21,.10),0),("reed leaf",(.15,.115,.05),(.30,.235,.115),.4),("reed plume",(.40,.35,.28),(.62,.57,.49),.55)):
        m=Mat(n,Roughness=.7,Specular_IOR_Level=.25); c=m.mix(m.n("ObjectInfo",5),a,b); m.set("Base Color",c); tr and m.out(m.n("MixShader",i_0=tr,i_1=m.b.outputs[0],i_2=m.n("BsdfTranslucent",i_0=c))); o.append(m.m)
    return o
class Reeds:
    """tufts along a shore: n of them between x0..x1, from -2.5 m in the water to `deep` m on land ; they sway"""
    def __init__(s,bank,x=(-60,60),n=900,deep=9.,wind=(-.7,.7),h=3.,seed=1,keep=None):
        r=np.random.default_rng(seed); ms=reed_mats(); w=np.array(wind,float); s.T=[]
        for k in range(7):
            V,F,M=clump(seed*10+k,h=h*(.85+.05*k),lean=(w[0]*.26,w[1]*.26)); o=mesh(f"reeds{k}",V,F,ms,{},None,0,smooth=True); o.data.polygons.foreach_set("material_index",M.astype(np.int32)); bpy.context.scene.collection.objects.unlink(o); s.T.append(o.data)
        xs=r.uniform(*x,n*2); d=-2.6+(deep+2.6)*r.random(n*2)**1.5; dens=bank.N.fbm(xs/14,d/8+5,3); k=dens>-.12; xs,d=xs[k][:n],d[k][:n]; ys=bank.shore(xs)+bank.sd*d; zs=np.maximum(bank.z(xs,ys),-.5)-.05; s.O=[]
        for i,(a,b,c) in enumerate(zip(xs,ys,zs)):
            if keep is not None and not keep(a,b): continue
            o=bpy.data.objects.new("reed",s.T[i%7]); bpy.context.scene.collection.objects.link(o); q=r.uniform(.75,1.25); e=Matrix.Translation((a,b,c))@Matrix.Rotation(r.normal(0,.35),4,"Z")@Matrix.Diagonal((q,q,q*r.uniform(.85,1.1),1)); o.matrix_world=e; s.O.append((o,e,r.uniform(0,6.28),a,b))
        s.w=w; s.P=np.array([(p,a,b) for _,_,p,a,b in s.O])
    def tick(s,t,k=1.):
        if not len(s.P): return
        u=s.P[:,1]*s.w[0]+s.P[:,2]*s.w[1]; g=(.5+.5*np.sin(t*1.1-u*.22+.6*np.sin(u*.05)))*.10*k+.03*k*np.sin(t*3.1+s.P[:,0])+.02*k*np.sin(t*5.3+s.P[:,0]*2); 
        for (o,e,_,_,_),a in zip(s.O,g): o.matrix_world=e@Matrix([(1,0,a*s.w[0],0),(0,1,a*s.w[1],0),(0,0,1,0),(0,0,0,1)])
def wood_mat():
    m=bpy.data.materials.get("hill wood")
    if m: return m
    m=Mat("hill wood",Roughness=1.,Specular_IOR_Level=.1); P=m.n("NewGeometry",0); Nz=m.n("SeparateXYZ",2,i_Vector=m.n("NewGeometry",1)); v=m.n("TexVoronoi",0,i_Vector=P,i_Scale=.17); cl=m.n("TexVoronoi",1,i_Vector=P,i_Scale=.17); a=m.noise(P,.012,6.,.6); c=m.mix(m.ramp(a,.42,.62),(.022,.030,.015),(.075,.060,.032)); c=m.mix(.55,c,m.mix(1.,c,m.mix(m.n("SeparateColor",0,i_0=cl),(.45,.5,.4),(1.7,1.5,1.3)),"MULTIPLY")); c=m.mix(m.ramp(Nz,.62,.42),c,(.11,.072,.050)); m.set("Base Color",c); m.set("Normal",m.bump(m.ma("MULTIPLY",v,-3.2),1.)); return m.m
class Hills:
    """ridges one behind the other ; at = list of (distance y, height, width x)"""
    def __init__(s,side=1,rows=((900,90),(1900,210),(3600,380),(6800,620)),cx=0.,seed=11,span=4.):
        for k,(d,h) in enumerate(rows):
            N=NS(seed+k*3); w=d*span; n,m=560,90; x=np.linspace(-w/2,w/2,n); u=np.linspace(0,1,m); X,U=np.meshgrid(x,u,indexing="ij"); Y=d*(1+.55*U); L=h*4.2; R=N.fbm(X/L,Y/L*.9,7,.52,True); S=.45+.75*N.fbm(X/(L*2.6)+5,Y/(L*3),3); Z=h*np.clip(R*.62+S*.62,0,1.6)*np.sin(np.clip(U*1.25,0,1)*np.pi*.5)**.8*(1-S_((U-.8)/.2)*.5)-4; mesh(f"hills{k}",np.stack([cx+X,side*Y,Z],-1).reshape(-1,3),grid(n,m) if side<0 else grid(n,m)[:,::-1],wood_mat())
class Cliff:
    """the red cliff: a wall of thick-bedded red sandstone with joints, overhangs, fallen blocks, water stains, bushes ; at = middle of its foot, rot = direction it looks to"""
    def __init__(s,at=(0,0),rot=-math.pi/2,L=300.,H=52.,seed=21,res=(1500,560),sign=None):
        N=NS(seed); M_=NS(seed+1); n,m=res; x=np.linspace(-L/2,L/2,n); v=np.linspace(0,1,m); X,U=np.meshgrid(x,v,indexing="ij"); top=H*(.80+.34*N.fbm(x/95,0*x+1.,5)+.05*N.fbm(x/9,0*x,3))*(S_((L/2-np.abs(x))/(L*.20))*.86+.14); Z=-2.5+(top[:,None]+2.5)*np.minimum(U/.80,1)
        g=13.*N.fbm(X/70,Z/160,4)+7.*N.fbm(X/21,Z/60+3,4)+2.6*N.fbm(X/8,Z/13+7,4); wX=1.7*N.fbm(X/7+4,Z/7,4); wZ=1.1*N.fbm(X/9,Z/5+2,4)          # bays and buttresses
        dip=Z+.10*X+3.*N.fbm(X/40,Z/40,3)+wZ; bed=np.cumsum(np.random.default_rng(seed).gamma(1.6,2.3,60)+.5); i=np.searchsorted(bed,dip+8); hard=np.random.default_rng(seed+5).uniform(-1,1,80)[np.clip(i,0,79)]; lo=np.r_[0,bed][np.clip(i,0,60)]; hi=np.r_[bed,bed[-1]+5][np.clip(i,0,60)]; fr=(dip+8-lo)/(hi-lo); seam=np.exp(-(np.minimum(fr,1-fr)*(hi-lo)/.16)**2); g+=.95*hard*(.6+.6*N.fbm(X/26,i*3.7,3))+.35*np.sin(np.clip(fr,0,1)*np.pi)-.8*seam*np.clip(.35+1.5*N.fbm(X/11,Z/9+4,4),0,1)
        # upright joints: blocks between cracks stand forward or back
        jx=X+5.5*N.fbm(X/24,Z/30,4)+wX+.10*Z+1.3*hard; cb=np.cumsum(np.random.default_rng(seed+2).gamma(1.3,6.,160)+1.2)-L*.62; q=np.clip(np.searchsorted(cb,jx),1,159); a=(jx-cb[q-1]); b=(cb[q]-jx); blk=np.random.default_rng(seed+3).uniform(-1,1,(200,90))[q,np.clip((i//3),0,89)]; crack=np.exp(-(np.minimum(a,b)/.22)**2); g+=1.35*blk*S_(np.minimum(a,b)/.5)-1.25*crack*np.clip(.15+1.7*N.fbm(X/13,Z/17,4),0,1)
        g+=.55*N.fbm(X/3.1,Z/2.3,5)+.16*N.fbm(X/.8,Z/.5,4); back=S_((U-.80)/.20); slope=.16*Z+back*30.+3.*back*N.fbm(X/20,U*9,4); tal=np.clip(3.2*N.fbm(X/24,0*X+9,3)+1.6,0,5)*np.exp(-np.maximum(Z,0)/3.4)*1.7*(1+.5*N.fbm(X/2.3,Z/2.,3)); Y=-(g)+slope-tal; Z2=Z+back*(5.+4*N.fbm(X/17,U*12,4)); under=.9*np.exp(-((Z-1.1)/1.0)**2); Y=Y+under          # washed out at the line of the water
        P=np.stack([X,Y,Z2],-1); hang=1.-S_((Z-1.4)/2.6); m_=Mat("red cliff",Roughness=.88,Specular_IOR_Level=.3); W=m_.n("TexCoord",3); w2=m_.vm("MULTIPLY",W,(.35,.35,1.7)); z=m_.n("SeparateXYZ",2,i_Vector=W); nz=m_.noise; bd=m_.at("bed"); c=m_.mix(m_.ma("MULTIPLY_ADD",bd,.5,.5),(.120,.046,.030),(.265,.120,.072)); c=m_.mix(m_.ma("MULTIPLY",m_.ramp(nz(w2,.9,7.,.62),.42,.68),.75),c,(.215,.125,.088)); c=m_.mix(m_.ramp(nz(W,.35,7.,.65),.56,.78),c,(.105,.038,.026)); st=m_.ramp(nz(m_.vm("MULTIPLY",W,(.62,.62,.055)),1.,5.,.6),.55,.74); c=m_.mix(m_.ma("MULTIPLY",st,.72),c,(.030,.024,.021)); mo=m_.ma("MULTIPLY",m_.ramp(nz(W,.9,7.,.7),.56,.66),m_.at("ledge")); c=m_.mix(mo,c,m_.mix(nz(W,7.,3.),(.025,.030,.010),(.11,.095,.035))); wt=m_.at("wet"); c=m_.mix(m_.ma("MULTIPLY",wt,.8),c,(.028,.022,.018)); cr=m_.at("crack"); c=m_.mix(m_.ma("MULTIPLY",cr,.65),c,(.03,.016,.012)); m_.set("Base Color",c); m_.set("Roughness",m_.ma("SUBTRACT",.9,m_.ma("MULTIPLY",wt,.5))); h=m_.ma("ADD",m_.ma("MULTIPLY",nz(w2,2.4,9.,.66),.55),m_.ma("MULTIPLY",nz(W,13.,6.,.7),.07)); m_.set("Normal",m_.bump(h,1.))
        e=np.gradient(Z2,axis=1)/(np.hypot(np.gradient(Y,axis=1),np.gradient(Z2,axis=1))+1e-6); ledge=np.clip(1-e*1.35,0,1)+S_((U-.78)/.05); F=grid(n,m); s.o=mesh("red cliff",P.reshape(-1,3),F,m_,dict(bed=(hard+.35*blk).ravel(),crack=np.clip(crack*np.clip(.15+1.7*N.fbm(X/13,Z/17,4),0,1)+seam*np.clip(.3+1.5*N.fbm(X/11,Z/9+4,4),0,1)*.8,0,1).ravel(),ledge=np.clip(ledge,0,1).ravel(),wet=np.clip(hang,0,1).ravel())); s.M=Matrix.Translation((at[0],at[1],0))@Matrix.Rotation(rot+math.pi/2,4,"Z"); s.o.matrix_world=s.M; r=np.random.default_rng(seed+9); s.P=P
        # blocks at the foot, bushes and small pines on ledges and on the top
        V,Fb=rock(seed); rk=mesh("fallen block",V,Fb,m_,dict(bed=np.zeros(len(V)),crack=np.zeros(len(V)),ledge=np.full(len(V),.35),wet=S_((.25-V[:,2])/.5)*.9)); bpy.context.scene.collection.objects.unlink(rk)
        for k in range(150): a=r.integers(20,n-20); q=P[a,np.searchsorted(Z[a],.3)]; sc=r.gamma(1.5,.7)+.3; o=bpy.data.objects.new("block",rk.data); bpy.context.scene.collection.objects.link(o); o.matrix_world=s.M@Matrix.Translation((q[0]+r.normal(0,1.5),q[1]-abs(r.normal(0,2.4))-.3,r.uniform(-.7,.25)*sc))@Matrix.Rotation(r.uniform(0,6.28),4,"Z")@Matrix.Rotation(r.normal(0,.35),4,"X")@Matrix.Diagonal((sc*r.uniform(.8,1.5),sc,sc*r.uniform(.6,1.),1))
        B=[bush(seed+k) for k in range(4)]; lw=np.clip(ledge,0,1)*(Z>6)*(e<.55); idx=np.flatnonzero((lw>.35).ravel()); ch=r.choice(idx,min(900,len(idx)),replace=False) if len(idx) else []
        for k in ch: q=P.reshape(-1,3)[k]; o=bpy.data.objects.new("bush",B[k%4]); bpy.context.scene.collection.objects.link(o); sc=r.uniform(.5,1.5)*(1.9 if U.reshape(-1)[k]>.8 else .8); o.matrix_world=s.M@Matrix.Translation((q[0],q[1]-.1,q[2]-.1))@Matrix.Rotation(r.uniform(0,6.28),4,"Z")@Matrix.Scale(sc,4)
def rock(seed,n=40,m=26):
    N=NS(seed+40); th,ph=np.meshgrid(np.linspace(0,np.pi,m),np.arange(n)/n*2*np.pi,indexing="ij"); d=np.stack([np.sin(th)*np.cos(ph),np.sin(th)*np.sin(ph),np.cos(th)],-1); q=np.sign(d)*np.abs(d)**.45; q=q/np.maximum(np.abs(q).max(-1,keepdims=True)*.55+.45*np.linalg.norm(q,axis=-1,keepdims=True),1e-6); s=1+.16*N.fbm(d[...,0]*2+3,d[...,1]*2+d[...,2]*1.7,4); return (q*s[...,None]).reshape(-1,3),grid(m,n,True)
def bush(seed,n=1500):
    """winter bush or small pine: a cloud of little leaves on a few twigs"""
    r=np.random.default_rng(seed); m=bpy.data.materials.get("bush leaf")
    if not m: q=Mat("bush leaf",Roughness=.7,Specular_IOR_Level=.2); c=q.mix(q.n("ObjectInfo",5),(.020,.030,.012),(.085,.070,.028)); q.set("Base Color",c); m=q.m
    c=r.normal(0,[.42,.42,.30],(9,3))+[0,0,.75]; k=r.integers(0,9,n); p=c[k]+r.normal(0,.17,(n,3)); a=un(r.normal(size=(n,3)))*.045; b=un(np.cross(a,r.normal(size=(n,3))))*.030; V=np.stack([p-a-b,p+a-b,p+a+b,p-a+b],1).reshape(-1,3); F=np.arange(4*n).reshape(-1,4); tw=[]; 
    for j in range(9): t=np.linspace(0,1,5)[:,None]; tw.append(tube(c[j]*t**.8+[0,0,0],np.linspace(.03,.008,5),5).reshape(-1,3)); F=np.concatenate([F,grid(5,5,True)+len(V)+25*j])
    V=np.concatenate([V]+tw); o=mesh(f"bush{seed}",V,F,m); bpy.context.scene.collection.objects.unlink(o); return o.data
