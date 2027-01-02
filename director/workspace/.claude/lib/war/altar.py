"""altar.py : the altar of the seven stars on Nanping hill.  A=Altar(lod=0|1, seed=0, tables=True) ; metres, origin in the middle of the foot, z=0 = trodden ground round it, front (steps used by Zhuge) to -y
three round tiers of rammed earth, each 0.70 high, radii A.R ; A.top z of the upper floor ; A.z(x,y) height of ground or tier ; A.at: flags28 (foot), flags28_top, flags28_col, flags64, flags64_top, table, censer, bowl, star, cock, steps (lower middle), stand (where Zhuge prays), attendants"""
import sys,os,math,numpy as np; H_=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[p for p in(H_,os.path.dirname(H_)) if p not in sys.path]
from geo import *; Z3=np.array([0,0,1.])
COL=dict(east=(.012,.085,.080),north=(.008,.009,.012),west=(.52,.50,.45),south=(.30,.018,.012),middle=(.42,.24,.030))
class Altar:
    R=(13.6,9.4,5.3); H=.70; SW=1.25          # radii, height of a tier, half width of the steps
    def __init__(s,lod=0,seed=0,tables=True,trees=True,grass=1.,hill=True,lit=0.,coll=None,fires=True):
        import bpy,mats; s.lod=lod; s.M=mats.Mats(lod,"wu","a"); s.M.earth=s.earth; s.M.ground=s.ground; s.M.bark=s.bark; s.M.needle=s.needle; s.M.blade_=s.grassm; s.M.blackr=s.M.black; s.M.redr=s.M.red; s.r=np.random.default_rng(seed); s.b=Bag(seed,lod); s.top=3*s.H; s.at={}; s.root=bpy.data.objects.new("altar",None); s.coll=coll or bpy.context.scene.collection; s.coll.objects.link(s.root); s.P=[]
        s.tiers(); s.flags(); s.objs=s.b.make("altar",s.M,s.coll,s.root); hill and s.hillside(); grass and s.grass(grass); trees and s.pines(); tables and s.furnish(lit,fires)
    # ------------------------------------------------ surfaces
    def earth(s,m):
        """rammed earth: layers 9 cm high, holes of the rammer, cracks, washed-out foot, sparse moss"""
        M=s.M; P=M.P(m); x,y,z=[m.n("SeparateXYZ",i,i_0=P) for i in range(3)]; nz=m.n("SeparateXYZ",2,i_0=m.n("NewGeometry",1)); up=m.ramp(nz,.5,.9); wob=m.ma("MULTIPLY",m.noise(P,.8,4.),.05); lay=m.ma("FRACT",m.ma("DIVIDE",m.ma("ADD",z,wob),.092)); ln=m.ma("MAXIMUM",m.ramp(lay,.0,.13,1.,0.),m.ramp(lay,.90,1.)); lid=m.ma("FLOOR",m.ma("DIVIDE",m.ma("ADD",z,wob),.092)); tone=m.n("TexWhiteNoise",0,noise_dimensions="1D",i_W=lid); n=m.noise(P,5.,8.,.68); n2=m.noise(P,42.,6.,.7); v=m.n("TexVoronoi",0,i_0=P,i_Scale=26.); peb=m.ramp(v,.10,.20,1.,0.); c=m.mix(n,(.085,.053,.031),(.200,.135,.082)); c=m.mix(m.ma("MULTIPLY",tone,.45),c,(.20,.115,.055)); c=m.mix(m.ma("MULTIPLY",m.ma("MULTIPLY",ln,.60),m.ma("SUBTRACT",1.,up)),c,(.050,.029,.016)); c=m.mix(m.ma("MULTIPLY",peb,.35),c,(.26,.22,.17)); ck=m.n("TexVoronoi",0,i_0=m.vm("ADD",P,m.vm("SCALE",m.noise(P,1.5,4.,out=1),i_Scale=.5)),i_Scale=1.7,feature="DISTANCE_TO_EDGE"); cr=m.ramp(ck,.0,.020,1.,0.); cr=m.ma("MULTIPLY",cr,m.ramp(m.noise(P,.45,3.),.50,.66)); c=m.mix(m.ma("MULTIPLY",cr,.7),c,(.030,.018,.011)); tr=m.ramp(m.noise(P,.6,5.),.42,.62); c=m.mix(m.ma("MULTIPLY",m.ma("MULTIPLY",up,tr),.6),c,(.245,.185,.120)); mo=m.ma("MULTIPLY",m.ramp(m.noise(P,2.2,7.,.66),.55,.68),m.ma("SUBTRACT",1.,m.ma("MULTIPLY",up,.55))); c=m.mix(m.ma("MULTIPLY",mo,.55),c,(.050,.062,.020)); h=m.ma("ADD",m.ma("ADD",m.ma("MULTIPLY",n,.9),m.ma("MULTIPLY",n2,.35)),m.ma("SUBTRACT",m.ma("MULTIPLY",peb,.12),m.ma("ADD",m.ma("MULTIPLY",cr,.7),m.ma("MULTIPLY",m.ma("MULTIPLY",ln,.55),m.ma("SUBTRACT",1.,up))))); return M.finish(m,c,.93,h,.016,burn=False,wet=False,shine=.18)
    def ground(s,m):
        M=s.M; P=M.P(m); g=m.at("path"); n=m.noise(P,.55,8.,.64); n2=m.noise(P,19.,6.,.7); v=m.n("TexVoronoi",0,i_0=P,i_Scale=15.); c=m.mix(n,(.036,.029,.014),(.092,.072,.034)); c=m.mix(m.ma("MULTIPLY",m.ramp(n2,.45,.7),.5),c,(.085,.075,.030)); c=m.mix(g,c,m.mix(n,(.095,.066,.040),(.165,.120,.078))); c=m.mix(m.ma("MULTIPLY",m.ramp(v,.08,.16,1.,0.),.5),c,(.24,.21,.17)); return M.finish(m,c,.95,m.ma("ADD",m.ma("MULTIPLY",n,2.),m.ma("ADD",n2,m.ma("MULTIPLY",m.ramp(v,.06,.20,1.,0.),.35))),.03,burn=False,wet=False,shine=.15)
    def bark(s,m):
        M=s.M; g=m.at("g",1); P=M.P(m); v=m.n("TexVoronoi",0,i_0=m.vm("MULTIPLY",P,(9.,9.,2.6)),feature="DISTANCE_TO_EDGE",i_Randomness=1.); f=m.ramp(v,.0,.22); n=m.noise(P,14.,7.,.7); c=m.mix(f,(.018,.010,.006),m.mix(n,(.085,.045,.026),(.19,.110,.068))); return M.finish(m,c,.9,m.ma("ADD",m.ma("MULTIPLY",f,1.4),m.ma("MULTIPLY",n,.5)),.03,burn=False,wet=False,shine=.15)
    def needle(s,m): q=m.n("Attribute",2,attribute_name="var"); o=m.n("ObjectInfo",5); c=m.mix(q,(.010,.022,.008),(.036,.060,.018)); c=m.mix(m.ma("MULTIPLY",o,.4),c,(.045,.050,.016)); m.set("Base Color",c); m.set("Roughness",.5); m.set("Specular IOR Level",.35); return m
    def grassm(s,m): q=m.n("Attribute",2,attribute_name="var"); t=m.n("HairInfo",1); c=m.mix(q,(.045,.060,.014),(.165,.145,.055)); c=m.mix(t,m.mix(1.,c,(.35,.35,.35),"MULTIPLY"),c); m.set("Base Color",c); m.set("Roughness",.6); m.set("Specular IOR Level",.25); return m
    # ------------------------------------------------ form
    def rim(s,k,a): return s.R[k]+.045*np.sin(a*3+k)+.03*np.sin(a*7+k*2)+.018*np.sin(a*19+k*5)
    def z(s,x,y):
        x,y=np.asarray(x,float),np.asarray(y,float); d=np.hypot(x,y); a=np.arctan2(y,x); h=s.hz(x,y)
        for k in range(3): h=np.where(d<s.rim(k,a)-.05,(k+1)*s.H,h)
        for k in range(3):          # the steps on four sides
            for ax in range(4): c,q=math.cos(ax*math.pi/2-math.pi/2),math.sin(ax*math.pi/2-math.pi/2); u=x*c+y*q; v=-x*q+y*c; i=np.ceil((s.R[k]+1.35-u)/.27-1e-6); on=(np.abs(v)<s.SW)&(u>s.R[k]-.1)&(u<s.R[k]+1.35); h=np.where(on,np.maximum(h,k*s.H+np.clip(i,0,5)*.14),h)
        return h
    def hz(s,x,y): d=np.hypot(x,y); return np.where(d<17,0.,-.022*np.maximum(d-17,0)**1.45)+(.10*np.sin(x*.23+1)*np.sin(y*.19)+.05*np.sin(x*.61)*np.cos(y*.53+2))*S_((d-14.5)/5)
    def tiers(s):
        b=s.b; n=(560,280)[min(s.lod,1)]; a=np.arange(n)/n*2*np.pi; r=s.r
        nn=lambda q,k:.5*(np.sin(a*17+q*3+k)+np.sin(a*41+q*5+k*2)*.6+np.sin(a*97+q*2)*.35)
        for k in range(3):
            z0=k*s.H; R=s.rim(k,a); pr=[(.30,-.06),(.17,.02),(.105,.06),(.085,.18),(.075,.34),(.055,.50),(.035,.62),(.010,.672),(-.030,.695),(-.09,.700),(-.35,.700)]; 
            inner=(s.R[k+1]-.2 if k<2 else .01); rr=[R+d+.016*nn(i,k)*(1-.5*(i>7)) for i,(d,z) in enumerate(pr)]; zz=[np.full(n,z0+z)+(.006*nn(i+5,k) if i>6 else 0) for i,(d,z) in enumerate(pr)]
            m=max(int((s.R[k]-.35-inner)/(.35 if s.lod<1 else .6)),3)
            for q in np.linspace(0,1,m+1)[1:]: rq=(R-.35)*(1-q)+inner*q; rr.append(rq); zz.append(z0+s.H+.012*np.sin(rq*3.1*np.cos(a)+k)*np.sin(rq*2.7*np.sin(a)+1)*(q<1))
            V=np.stack([np.stack([p*np.cos(a),p*np.sin(a),q],1) for p,q in zip(rr,zz)]); b.add("earth",V,grid(len(V),n,True),V,.5,0.,True)
            # log edging held by pegs, on the lip
            # steps on four sides: split logs holding the earth
            for ax in range(4):
                t=ax*math.pi/2-math.pi/2; d=np.array([math.cos(t),math.sin(t),0]); sd=np.array([-math.sin(t),math.cos(t),0]); w=s.SW
                for i in range(5):
                    u1=s.R[k]+1.35-.27*i; u0=s.R[k]-.25; h=z0+.14*(i+1); m_=18; yv=np.linspace(-w,w,m_); jit=.008*np.sin(yv*5+i+ax); c=lambda u,z:np.stack([d*(u)+sd*q+Z3*(z+j) for q,j in zip(yv,jit)]); X=np.stack([c(u1-.05,h-.15),c(u1-.05,h-.012),c(u1-.10,h-.004),c(u1-.30,h)],0) if i<4 else np.stack([c(u1-.05,h-.15),c(u1-.05,h-.012),c(u1-.10,h-.004),c(u0-.3,h)],0); b.sheet("earth",X,X,flip=False)
                    b.poles("round",[d*(u1-.055)+sd*(-w-.09)+Z3*(h-.062)],[d*(u1-.055)+sd*(w+.09)+Z3*(h-.062+r.normal(0,.008))],.066,.060,rings=6,wob=.008); [b.poles("round",[d*(u1+.030)+sd*g*(w-.16+r.normal(0,.05))+Z3*(h-.32)],[d*(u1+.022)+sd*g*(w-.16)+Z3*(h+.015)],.026,.024) for g in(-1,1)]
                for g in(-1,1): X=np.stack([np.stack([d*(s.R[k]+1.40-.27*i*1.)+sd*g*(w+.02)+Z3*(z0-.05),d*(s.R[k]+1.40-.27*i)+sd*g*(w+.0)+Z3*(z0+.14*min(i+.35,5)-.03)]) for i in np.linspace(0,6.2,14)]); b.sheet("earth",X,X,flip=g>0)
    def flags(s):
        b=s.b; r=s.r; F=[];T=[];C=[]
        for side,a0,col in(("east",0,"east"),("north",90,"north"),("west",180,"west"),("south",270,"south")):
            for i in range(7): a=math.radians(a0+(i-3)*11.6+(0 if abs(i-3)>0 else 0)+(5.8 if 0 else 0)); q=s.R[0]-.62; a+=.10*(1 if i>=3 else -1)*(1 if i!=3 else .0); F.append((q*math.cos(a),q*math.sin(a),s.H)); C.append(COL[col])
        for (x,y,z) in F: l=r.normal(0,.008,2); p=np.array([x,y,z]); q=p+np.array([l[0]*4.6,l[1]*4.6,4.6]); b.poles("blackr",[p-Z3*.1],[q],.030,.018,rings=7,wob=.012); b.lathe("gilt",[(.018,-.02),(.032,.0),(.030,.03),(.012,.05),(.018,.07),(.001,.20)],q,n=16); T.append(q); b.lathe("earth",[(.16,-.02),(.10,.045),(.04,.07)],p,n=14,wob=.1)
        s.at.update(flags28=F,flags28_top=np.array(T),flags28_col=np.array(C)); F=[];T=[]
        for i in range(64):
            a=(i+.5)/64*2*np.pi; 
            q=s.R[1]-.50; F.append((q*math.cos(a),q*math.sin(a),2*s.H)); p=np.array(F[-1]); l=r.normal(0,.008,2); e=p+np.array([l[0]*3.4,l[1]*3.4,3.4]); b.poles("bamboo",[p-Z3*.1],[e],.020,.013,rings=6,wob=.010); b.lathe("gilt",[(.012,-.01),(.020,.01),(.010,.03),(.001,.11)],e,n=12); T.append(e)
        s.at.update(flags64=np.array(F),flags64_top=np.array(T),flags64_col=COL["middle"],steps=(0,-s.R[0]-1.5,0),stand=(0,-1.15,s.top),stepfoot=[(0,-s.R[k]-1.4,k*s.H) for k in range(3)]); s.at["flags28"]=np.array(s.at["flags28"])
    def furnish(s,lit,fires):
        import props as P; L=min(s.lod,1); z=s.top; put=lambda p,x,y,z,r=0:(setattr(p.root,"parent",s.root),setattr(p.root,"location",(x,y,z)),setattr(p.root,"rotation_euler",(0,0,math.radians(r))),p.light(lit),s.P.append(p))[0] or p
        M=s.M; M2=None; t=put(P.incense_table(L,coll=s.coll),0,.15,z,0); h=z+.822; s.censer=put(P.censer(L,coll=s.coll),0,.10,h); s.bowl=put(P.bowl(L,coll=s.coll),-.36,.06,h); put(P.slips(L,coll=s.coll),.40,.02,h,6); s.lampsP=[put(P.tablelamp(L,coll=s.coll),g*.62,.20,h) for g in(-1,1)]; s.star=put(P.starpole(L,coll=s.coll),1.75,1.0,z); s.cock=put(P.cockpole(L,coll=s.coll),-1.75,1.0,z); put(P.floormat(1.5,1.0,L,coll=s.coll),0,-1.15,z)
        if fires: s.braz=[put(P.brazier(L,coll=s.coll),g*3.3,-2.6,z) for g in(-1,1)]
        s.at.update(table=(0,.15,h),censer=(0,.10,h),smoke=(0,.10,h+.25),bowl=(-.36,.06,h+.06),star=(1.75,1.0,z),cock=(-1.75,1.0,z),attendants=[(-1.75,.72,z),(1.75,.72,z),(-1.35,-.35,z),(1.35,-.35,z)],guards28=np.array(s.at["flags28"])*[1.03,1.03,1],lamps=[(g*.62,.20,h+.27) for g in(-1,1)]); [s.at.update(braziers=[(g*3.3,-2.6,z+.3) for g in(-1,1)])]
    # ------------------------------------------------ the hill
    def hillside(s):
        from bk import mesh; n=(300,170)[min(s.lod,1)]; u=np.linspace(-1,1,n); u=np.sign(u)*np.abs(u)**1.7*95; X,Y=np.meshgrid(u,u,indexing="ij"); Z=s.hz(X,Y); d=np.hypot(X,Y); Z=np.where(d<12.5,-.25,Z)-.0; r=s.r
        pth=np.maximum(np.exp(-((np.hypot(X,Y)-15.2)/1.5)**2)*.85,np.exp(-((X-1.5*np.sin(Y*.16))/1.15)**2)*(Y<-12)); Z=Z-.05*pth*(d>13); V=np.stack([X,Y,Z],-1).reshape(-1,3); o=mesh("hill",V,grid(n,n)[:,::-1],s.M("ground"),dict(path=pth.ravel(),g=V,pid=np.zeros(len(V)),edge=np.zeros(len(V))),None,0,0,True,s.coll); o.parent=s.root; 
        if (lambda p:np.array(p.normal)[2])(o.data.polygons[len(o.data.polygons)//3])<0: o.data.flip_normals()
        s.hillo=o; b=Bag(77,min(s.lod,1))
        for i in range(120):          # boulders and stones
            a=r.random()*6.283; q=r.uniform(16.5,48) if i<60 else r.uniform(14.8,24); x,y=q*math.cos(a),q*math.sin(a); 
            if abs(x-1.5*math.sin(y*.16))<2.2 and y<0: continue
            R_=r.uniform(.25,.95) if i<60 and q>19 else r.uniform(.05,.16); t,f=np.linspace(0,np.pi,13),np.arange(18)/18*6.283; D=np.stack([np.outer(np.sin(t),np.cos(f)),np.outer(np.sin(t),np.sin(f)),np.outer(np.cos(t),0*f+1)],-1); k=r.uniform(1,4,3); h=1+.20*np.sin(D[...,0]*k[0]*2+1)+.16*np.sin(D[...,1]*k[1]*2.5+2)+.14*np.sin(D[...,2]*k[2]*3+D[...,0]*4); b.add("stone",D*(h*R_)[...,None]*[1.2,.9,.62]@rot(z=r.random()*360)[:3,:3]+[x,y,float(s.hz(x,y))+R_*.12],grid(13,18,True)[:,::-1],D*R_,.5)
        b.make("stones",s.M,s.coll,s.root)
    def grass(s,k):
        """tufts on the hill and sparse on the foot and lips of the tiers"""
        from bk import curves; r=s.r; n=int((170000,60000)[min(s.lod,1)]*k); a=r.random(n)*6.283; q=14.5+36*r.random(n)**1.35; x,y=q*np.cos(a),q*np.sin(a); pth=np.maximum(np.exp(-((q-15.2)/1.2)**2)*.93,np.exp(-((x-1.5*np.sin(y*.16))/1.0)**2)*(y<-12)); tuft=np.sin(x*1.9+np.sin(y*1.1)*2)*np.sin(y*2.3+np.sin(x*.9)*2)+r.normal(0,.35,n); ok=(r.random(n)>pth)&(tuft>-.9); x,y=x[ok],y[ok]; z=s.hz(x,y)-.01; m=int(n*.05); a=r.random(m)*6.283; kk=r.integers(0,3,m); R=np.array([s.rim(k_,a_) for k_,a_ in zip(kk,a)]); out=r.random(m)<.72; rr=np.where(out,R+.10+r.exponential(.12,m),R-.05-r.exponential(.10,m)); zz=np.where(out,kk*s.H,(kk+1)*s.H)-.01; cl=np.sin(a*23+kk*2)+np.sin(a*61)*.7+r.normal(0,.3,m)>.45; cl&=~((np.abs(((a+np.pi/4)%(np.pi/2))-np.pi/4)*R<1.5)); cl&=np.where(kk>0,True,out|True); x=np.r_[x,(rr*np.cos(a))[cl]]; y=np.r_[y,(rr*np.sin(a))[cl]]; z=np.r_[z,zz[cl]]; N=len(x); rep=4; x,y,z=[np.repeat(v,rep)+(r.normal(0,.022,N*rep) if i<2 else 0) for i,v in enumerate((x,y,z))]; N*=rep; L=r.uniform(.07,.27,N)*(1-.55*(np.hypot(x,y)<14.3)); f=r.random(N)*6.283; u=np.linspace(0,1,5); bend=r.uniform(.15,.9,N); X=np.stack([x[:,None]+np.cos(f)[:,None]*(bend*L)[:,None]*u**1.8,y[:,None]+np.sin(f)[:,None]*(bend*L)[:,None]*u**1.8,z[:,None]+L[:,None]*u*(1-.25*bend[:,None]*u)],-1); o=curves("grass",X,np.repeat((.0034*np.array([1,.95,.8,.5,.08]))[None],N,0),s.M("blade_"),dict(var=r.random(N))); o.parent=s.root; s.grasso=o; s.grassX=X
    def pines(s,n=46):
        """four old pines, repeated with turns and sizes; branches in flat layers"""
        import bpy; from bk import curves; r=s.r; L=[]
        for v in range(4):
            b=Bag(40+v,min(s.lod,1)+0); q=np.random.default_rng(60+v); H=q.uniform(8.5,12.5); u=np.linspace(0,1,24); w=np.cumsum(q.normal(0,.075,(24,2)),0); T=np.stack([w[:,0]*1.2+.9*np.sin(u*2.2+v)*u,w[:,1]*1.2,u*H],1); b.pipe("bark",T,np.interp(u,[0,.03,.12,.6,1],[.34,.27,.22,.13,.035]),k=14); tips=[]; 
            for i in range(26):
                h=q.uniform(.34,1.); j=min(int(h*23),22); a=q.random()*6.283; l=(1.25-h)*q.uniform(2.6,4.4)+.5; t=np.linspace(0,1,12); d=np.array([math.cos(a),math.sin(a),0]); sd=np.cross(d,Z3); P=T[j]+d*(l*t)[:,None]+sd*(.18*l*np.sin(t*3+i))[:,None]+Z3*(l*(.16*t-.30*t**2+.22*t**4))[:,None]+np.cumsum(q.normal(0,.02,(12,3)),0); b.pipe("bark",P,np.interp(t,[0,1],[.055+.012*l,.012]),k=8)
                for c in range(3,12):
                    for g in(-1,1):
                        if q.random()<.18: continue
                        m=q.uniform(.3,.85)*(1.1-.04*c)*min(l/2.4,1.2); dd=un(d*.7+sd*g*q.uniform(.5,1.1)+Z3*q.uniform(.0,.35)); e=np.linspace(0,1,5); R_=P[c]+dd*(m*e)[:,None]+Z3*(.10*m*e**2)[:,None]; b.pipe("bark",R_,.010*(1-.6*e),k=4); tips+=[(R_[k_]+dd*.03,un(dd+Z3*.55+q.normal(0,.22,3))) for k_ in(2,3,4)]
            nb=(230,90)[min(s.lod,1)]; C=np.array([x[0] for x in tips]); D=np.array([x[1] for x in tips]); K=len(C); dirs=un(np.repeat(D,nb,0)*.55+un(q.normal(0,1,(K*nb,3)))*.95); base=np.repeat(C,nb,0)+np.repeat(D,nb,0)*(q.uniform(-.13,.07,K*nb))[:,None]; ln=q.uniform(.10,.17,K*nb)[:,None]; X=np.stack([base,base+dirs*ln*.55-Z3*.0,base+dirs*ln-Z3*.012],1); col=bpy.data.collections.new(f"pine{v}"); ob=b.make(f"pine{v}",s.M,col); rad=(.0013,.0026)[min(s.lod,1)]; o=curves(f"pine{v}.needles",X,np.repeat((rad*np.array([1,.9,.3]))[None],len(X),0),s.M("needle"),dict(var=q.random(len(X)))); bpy.context.scene.collection.objects.unlink(o); col.objects.link(o); L.append(col)
        k=0; s.trees=[]; pos=[]
        while k<n:
            a=r.random()*6.283; q=r.uniform(19.5,58); x,y=q*math.cos(a),q*math.sin(a)
            if (abs(x-1.5*math.sin(y*.16))<3.5 and y<0) or any(math.hypot(x-p,y-t)<3.4 for p,t in pos) or (y<0 and abs(math.atan2(x,-y))<.42): continue          # open towards the river and the way up
            pos.append((x,y)); e=bpy.data.objects.new(f"pine.{k}",None); e.instance_type="COLLECTION"; e.instance_collection=L[k%4]; c=r.uniform(.72,1.25); e.location=(x,y,float(s.hz(x,y))-.12); e.rotation_euler=(r.normal(0,.04),r.normal(0,.04),r.random()*6.283); e.scale=(c,c,c); s.coll.objects.link(e); e.parent=s.root; s.trees.append(e); k+=1
    def light(s,k): [p.light(k) for p in s.P]
