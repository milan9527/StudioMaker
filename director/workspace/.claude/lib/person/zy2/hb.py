"""hb.py : the head in Blender. H=Head('bald_2'); H.pose({expr:share},(look right-left, up-down)); all in metres, chin-free frame of the head (x his left, y back, z up)"""
import bpy,math,os,numpy as np; from bk import *
from mathutils.kdtree import KDTree
class Head:
    def __init__(s,n,tex="tex/",lod=None):
        h=np.load(f"d/{n}_head.npz"); z=np.load(f"d/{n}_dense.npz"); s.h=h; s.V=h["v"].astype(np.float64); s.E=h["E"]; b=np.load("d/base_s.npz"); s.ex=[str(x) for x in b["ex"]]; s.J={e:i for i,e in enumerate(s.ex)}; s.ball=h["ball"].astype(float); s.used=z["used"]; s.data,s.ind,s.ptr=z["data"],z["ind"],z["ptr"]; s.q=z["q"]; s.D=z["D"]; s.sg=float(z["sg"]); s.rows=np.repeat(np.arange(len(s.ptr)-1),np.diff(s.ptr)); s.lin=b["seen"]<14
        X=s.surf(s.V); s.X0=X; uv=z["uv"]; bk_=z["back"]; out=z["out"]; x,y,zc=X.T; ez=s.ball[:,2].mean(); ML=h["ML"]; mo=ML[[13,14]].mean(0); G_=lambda d,w:np.exp(-.5*(d/w)**2)
        nose=G_(x,13)*G_(zc-(ML[1,2]+4),15)*S_((-88-y)/14); fore=G_(x,30)*G_(zc-(ez+45),17)*(y<-40); chin=G_(x,13)*G_(zc-(ML[152,2]+10),9)*(y<-60); de=np.min([np.hypot(x-c[0],zc-c[2]) for c in s.ball],0)+np.where(y>-60,99,0); lipz=np.hypot((x-mo[0])/25.,(zc-mo[2])/9.)
        red=np.clip(.35*nose+.25*G_(np.abs(x)-38,13)*G_(zc-(ez-28),13)*(y<-40)+.22*S_((np.abs(x)-80)/6)*(np.abs(y)<30),0,1); oil=np.clip(nose+.7*fore+.5*chin,0,1); thin=S_((np.abs(x)-71)/5.)*(np.abs(y+1)<26)*(zc<46)*(zc>-20)
        cv=np.concatenate([h["up"].reshape(-1,3),h["lo"].reshape(-1,3)]).astype(float); near=np.flatnonzero(de<24); dd=np.full(len(X),99.); dd[near]=np.sqrt(((X[near][:,None]-cv[None,::3])**2).sum(-1)).min(1); lo=h["lo"].reshape(-1,3).astype(float); dl=np.full(len(X),99.); dl[near]=np.sqrt(((X[near][:,None]-lo[None,::3])**2).sum(-1)).min(1)
        at=dict(fold=np.load('d/wing.npy') if os.path.exists('d/wing.npy') else np.zeros(len(X)),rest=X/1000,oil=oil,red=red,thin=thin,rim=S_((1.9-dd)/1.1),wet=S_((1.0-dl)/.6),lidz=S_((15-de)/5.),inner=S_((z['deep']-.2)/11.),wall=S_(z['deep']/1.2),lipz=S_((1.5-lipz)/.5)*(y<-60),scd=np.load("d/scalp.npy") if os.path.exists("d/scalp.npy") and os.environ.get("HAIRF") else np.zeros(len(X)))
        s.m=[s.skin("skin",tex+"face"),s.skin("skin back",tex+"back",1.)]; s.o=mesh("head",X/1000,s.q,s.m,at,uv); s.o.data.polygons.foreach_set("material_index",bk_.astype(np.int32)); s.o.data.update(); s.eyes(); s.hairs(n); s.mouth(b); s.pose({},(0,0))
    # ---- skin on the fine grid
    def mul(s,P): w=s.data[:,None]*P[s.ind]; o=np.stack([np.bincount(s.rows,w[:,c],len(s.ptr)-1) for c in range(3)],1); return o
    def nrm(s,X):
        q=s.q; e=np.cross(X[q[:,2]]-X[q[:,0]],X[q[:,3]]-X[q[:,1]]); N=np.stack([np.bincount(q.ravel(),np.repeat(e[:,c],4),len(X)) for c in range(3)],1); return s.sg*N/(np.linalg.norm(N,axis=1,keepdims=True)+1e-12)
    def surf(s,V,extra=None): X=s.mul(V[s.used]); return X+s.nrm(X)*(s.D if extra is None else s.D+extra)[:,None]
    def skin(s,name,f,ud=0.):
        m=Mat(name); uv=m.n("UVMap",uv_map="uv"); uv=m.vm("SUBTRACT",uv,(ud,0,0))
        def img(p,col,intp="Cubic",out=0): q=m.t.nodes.new("ShaderNodeTexImage"); q.image=bpy.data.images.load(os.path.abspath(p)); q.interpolation=intp; q.extension="EXTEND"; q.image.colorspace_settings.name="sRGB" if col else "Non-Color"; m.link(uv,q.inputs[0]); return q.outputs[out]
        al=img(f+"_alb.png",1); hg=img(f+"_hgt.png",0); mk=img(f+"_msk.png",0,"Linear"); R=m.at("rest",1); lip=m.n("SeparateColor",0,i_0=mk); scalp=m.n("SeparateColor",1,i_0=mk)
        n1=m.noise(R,55.,3.); n2=m.noise(R,420.,3.); n3=m.noise(R,1500.,2.); col=m.mix(1.,al,m.vm("ADD",(1,1,1),m.vm("SCALE",(.10,.22,.22),i_Scale=m.ma("SUBTRACT",n1,.5))),"MULTIPLY"); col=m.mix(m.ma("MULTIPLY",m.at("red"),.5),col,m.mix(1.,col,(1.02,.80,.76),"MULTIPLY")); rim=m.at("rim"); col=m.mix(m.ma("MULTIPLY",rim,.88),col,(.47,.205,.15)); col=m.mix(m.ma('MULTIPLY',m.at('scd'),.80),col,(.030,.022,.019)); inn=m.at("inner"); col=m.mix(inn,m.mix(m.ma('MULTIPLY',m.at('wall'),.75),col,(.40,.165,.125)),(.045,.013,.010)); col=m.mix(m.ma('MULTIPLY',m.at('fold'),.38),col,m.mix(1.,col,(.80,.60,.54),'MULTIPLY')); m.base=col
        m.set("Base Color",col); m.b.subsurface_method="RANDOM_WALK_SKIN"; m.set("Subsurface Weight",m.ma("SUBTRACT",1.,m.ma("MULTIPLY",m.at("thin"),.62))); m.b.inputs["Subsurface Radius"].default_value=(1.,.36,.20); m.set("Subsurface Scale",m.ma("MULTIPLY",.0024,m.ma("SUBTRACT",1.,m.ma("MULTIPLY",m.at("thin"),.82)))); m.b.inputs["Subsurface IOR"].default_value=1.4; m.b.inputs["Subsurface Anisotropy"].default_value=.0
        ro=m.ma("ADD",.55,m.ma("MULTIPLY",m.at("oil"),-.12)); ro=m.ma("ADD",ro,m.ma("MULTIPLY",m.ma("SUBTRACT",n2,.5),.22)); ro=m.ma("SUBTRACT",ro,m.ma("MULTIPLY",lip,.10)); ro=m.ma("SUBTRACT",ro,m.ma("MULTIPLY",m.at("wet"),.3)); ro=m.ma('ADD',ro,m.ma('MULTIPLY',m.at('fold'),.25)); m.set("Roughness",m.ma("MAXIMUM",ro,.14)); m.set("Specular IOR Level",m.ma("MULTIPLY",.50,m.ma("SUBTRACT",1.,m.ma("MULTIPLY",inn,.5)))); m.set("Coat Weight",m.ma("ADD",m.ma("MULTIPLY",m.at("oil"),.09),.03)); m.set("Coat Roughness",.27); m.set("Coat IOR",1.4)
        # pores: small pits, larger on nose and inner cheek
        vo=m.n("TexVoronoi",0,i_Vector=m.vm("ADD",R,m.vm("SCALE",m.noise(R,300.,2.,out=1),i_Scale=.0006)),i_Scale=900.,i_Randomness=1.); pit=m.ramp(vo,.0,.42,1.,0.); pw=m.ma("ADD",.35,m.ma("MULTIPLY",m.at("oil"),.9)); pw=m.ma("MULTIPLY",pw,m.ma("SUBTRACT",1.,m.ma("MAXIMUM",lip,m.ma("MULTIPLY",m.at("lidz"),.8))))
        s.kh=m.n("Value"); s.kh.node.outputs[0].default_value=.48; hh=m.ma("MULTIPLY",m.ma("SUBTRACT",hg,.5),s.kh); hh=m.ma("SUBTRACT",hh,m.ma("MULTIPLY",m.ma("MULTIPLY",pit,pw),.021)); hh=m.ma("ADD",hh,m.ma("MULTIPLY",m.ma("SUBTRACT",n3,.5),.007)); m.set("Normal",m.bump(hh,.001,1.)); return m
    # ---- eyes: white with veins, iris with depth, a cornea that bulges
    def eyes(s):
        s.EY=[]; em=Mat("eye"); C=em.at("iris",1); rad=em.at("rad"); N_=em.vm("NORMALIZE",C); ang=em.n("CombineXYZ",i_0=em.n("SeparateXYZ",0,i_Vector=N_),i_1=em.n("SeparateXYZ",1,i_Vector=N_),i_2=em.ma("ADD",em.ma("MULTIPLY",rad,.22),em.at("eye"))); f1=em.noise(ang,7.,6.,.7,di=.6); f2=em.noise(ang,24.,5.,.75); fb=em.ramp(em.ma("ADD",em.ma("MULTIPLY",f1,.55),em.ma("MULTIPLY",f2,.45)),.36,.64); col=em.mix(fb,(.009,.0042,.0026),(.046,.020,.0095)); col=em.mix(em.ramp(em.ma("ABSOLUTE",em.ma("SUBTRACT",rad,.50)),.17,.0,0.,.55),col,em.mix(fb,(.030,.0125,.0055),(.090,.041,.017))); col=em.mix(em.ramp(rad,.76,1.0,0.,.93),col,(.0085,.0055,.0055)); s.pup=em.n("Value"); s.pup.node.outputs[0].default_value=.36; pr=s.pup; col=em.mix(em.ramp(em.ma("SUBTRACT",rad,pr),.035,-.015),col,(.0012,.0012,.0012))
        R=em.at("rest",1); v1=em.noise(R,190.,6.,.62,di=1.6); v2=em.noise(R,70.,5.,.6,di=2.2); wh=em.mix(em.ramp(rad,1.05,2.5),(.55,.515,.485),(.52,.42,.37)); wh=em.mix(em.ma("MULTIPLY",em.ramp(em.ma("ABSOLUTE",em.ma("SUBTRACT",v1,.5)),.018,.0),em.ramp(rad,1.25,2.4,0.,.42)),wh,(.60,.16,.12)); wh=em.mix(em.ma("MULTIPLY",em.ramp(em.ma("ABSOLUTE",em.ma("SUBTRACT",v2,.5)),.016,.0),em.ramp(rad,1.3,2.2,0.,.38)),wh,(.55,.13,.10)); wh=em.mix(em.ramp(em.at("lid"),1.5,-.3,0.,.55),wh,(.30,.19,.165)); col=em.mix(em.ramp(rad,.93,1.10),col,wh)
        em.set("Base Color",col); em.set("Roughness",.34); em.set("Specular IOR Level",em.ramp(rad,.98,1.12,0.,.40)); em.set("Subsurface Weight",em.ramp(rad,.98,1.15,0.,.6)); em.b.inputs["Subsurface Radius"].default_value=(1.,.55,.4); em.set("Subsurface Scale",.0016); em.set("Coat Weight",em.ramp(rad,1.0,1.1,0.,.8)); em.set("Coat Roughness",.045); em.set("Normal",em.bump(em.noise(R,320.,2.),.00006,em.ramp(rad,1.,1.3,0.,1.)))
        co=Mat("cornea"); tr=co.n("BsdfTransparent"); gl=co.n("BsdfGlossy",i_Roughness=.012); fr=co.n("Fresnel",i_IOR=1.376); mx=co.t.nodes.new("ShaderNodeMixShader"); co.link(fr,mx.inputs[0]); co.link(tr,mx.inputs[1]); co.link(gl,mx.inputs[2]); co.out(mx.outputs[0])
        for j,b in enumerate(s.ball):
            r,ri=b[3],b[4]; ia=math.asin(ri/r); m,k=170,240; th=np.r_[np.linspace(0,ia,70),np.linspace(ia,math.pi*.62,m-69)[1:]]; ph=np.linspace(0,2*math.pi,k,endpoint=False); A,B=np.meshgrid(th,ph,indexing="ij"); u=A/ia; P=np.stack([np.sin(A)*np.cos(B),-np.cos(A),np.sin(A)*np.sin(B)],-1)*r; pl=-math.cos(ia)*r; P[...,1]=np.where(u<1,pl+.75*S_((1.02-u)/.25)-.25*np.clip(1-u,0,1)+np.where(u<.4,.5*S_((.40-u)/.06),0),P[...,1]); iris=np.stack([np.sin(A)*np.cos(B)*r/ri,np.sin(A)*np.sin(B)*r/ri,0*A],-1)
            o=mesh(f"eye{j}",P.reshape(-1,3)/1000,grid(m,k,True)[:,::-1],em,dict(iris=iris.reshape(-1,3),rad=np.where(u<1,np.sin(A)*r/ri,1+(A-ia)/ia).ravel(),rest=P.reshape(-1,3)/1000+j*.1,lid=np.full(m*k,9.),eye=np.full(m*k,j*3.)))
            th=np.linspace(0,ia*1.45,60); A,B=np.meshgrid(th,ph,indexing="ij"); t=np.sin(A)*r; rc=7.9; h0=-math.cos(ia*1.12)*r; tb=math.sin(ia*1.12)*r; yc=h0+math.sqrt(rc*rc-tb*tb); ys=-np.sqrt(np.maximum(r*r-t*t,0))-.015; yb=yc-np.sqrt(np.maximum(rc*rc-t*t,0)); kk=6.; yy=-np.log(np.exp(-kk*(ys+14))+np.exp(-kk*(yb+14)))/kk-14; Q=np.stack([t*np.cos(B),yy,t*np.sin(B)],-1); c=mesh(f"cornea{j}",Q.reshape(-1,3)/1000,grid(60,k,True)[:,::-1],co); c.visible_shadow=False; s.EY.append((o,c,P.reshape(-1,3),b))
        # tear along the lower lid, flesh in the inner corner
        wl=Mat("tear"); tr=wl.n("BsdfTransparent"); gl=wl.n("BsdfGlossy",i_Roughness=.03); mx=wl.t.nodes.new("ShaderNodeMixShader"); wl.link(wl.ma("ADD",wl.n("Fresnel",i_IOR=1.34),.01),mx.inputs[0]); wl.link(tr,mx.inputs[1]); wl.link(gl,mx.inputs[2]); wl.out(mx.outputs[0]); fl=Mat("flesh",Base_Color=(.50,.215,.165),Roughness=.25,Subsurface_Weight=.8,Subsurface_Scale=.0015,Specular_IOR_Level=.5); fl.set("Coat Weight",.35); fl.set("Coat Roughness",.06); s.TL=[]
        for j,b in enumerate(s.ball):
            L=s.h["lo"][j].astype(float)[3:-3]; d=un(L-b[:3]); P=b[:3]+d*(b[3]+.10)+[0,0,.10]; k=len(P); r=.16*np.sin(np.pi*np.linspace(.06,.94,k))**.4; o=mesh(f"tear{j}",(tube(P,r,8)/1000).reshape(-1,3),grid(k,8,True),wl); o.visible_shadow=False; s.TL.append((o,P,r,s.bind(L)))
            sg=np.sign(b[0]); U=s.h["up"][j].astype(float); Lo=s.h["lo"][j].astype(float); i=np.argmin(np.abs(U[:,0])); c=(U[i]+Lo[i])/2; c=c+np.array([-sg*.7,2.3,-.25]); a,bb=np.meshgrid(np.linspace(0,np.pi,20),np.linspace(0,2*np.pi,30,endpoint=False),indexing="ij"); e=c+np.stack([np.sin(a)*np.cos(bb)*2.2,np.sin(a)*np.sin(bb)*1.3,np.cos(a)*1.15],-1); o=mesh(f"flesh{j}",e.reshape(-1,3)/1000,grid(20,30,True),fl,sub=1); s.TL.append((o,e.reshape(-1,3),None,s.bind(c[None])))
    def bind(s,P,k=4):
        if not hasattr(s,"kd"): f=s.used[(s.V[s.used][:,1]<-20)&~s.lin[s.used]]; s.kd=KDTree(len(f)); [s.kd.insert(s.V[i],int(i)) for i in f]; s.kd.balance()
        I=np.zeros((len(P),k),int); W=np.zeros((len(P),k))
        for a,p in enumerate(P): b=s.kd.find_n(p,k); I[a]=[x[1] for x in b]; w=np.array([1/(x[2]+.2)**2 for x in b]); W[a]=w/w.sum()
        return I,W
    def hairs(s,n):
        z=np.load(f"d/{n}_hairs.npz"); m=Mat("lash",Base_Color=(.010,.008,.007),Roughness=.5); u=np.linspace(0,1,12); s.LA=[]
        for j in(0,1):
            for up in(1,0): X=z[f"lash{j}{up}"].astype(float); ra=(.045 if up else .032)*np.clip((1-u)/.9+.05,0,1)**.8; o=curves(f"lash{j}{up}",X/1000,ra[None]/1000,m); s.LA.append((o,X,s.bind(X[:,0]),up,j))
        m=Mat("brow"); m.t.nodes.remove(m.b); b=m.t.nodes.new("ShaderNodeBsdfHairPrincipled"); b.parametrization="MELANIN"; b.inputs["Melanin"].default_value=1.; b.inputs["Melanin Redness"].default_value=.15; b.inputs["Roughness"].default_value=.34; b.inputs["Radial Roughness"].default_value=.45; m.out(b.outputs[0]); X=z["brow"].astype(float); u=np.linspace(0,1,X.shape[1]); rg=np.random.default_rng(3); ra=(.033*rg.uniform(.65,1.15,len(X)))[:,None]*np.clip((1-u)/.75+.06,0,1)[None]; s.BR=(curves("brow",X/1000,ra/1000,m),X,s.bind(X[:,0]))
    def mouth(s,b):
        s.TT=[]; tm=Mat("teeth",Base_Color=(.66,.60,.50),Roughness=.18,Subsurface_Weight=.6,Subsurface_Scale=.0012,Specular_IOR_Level=.5); gm=Mat("gums",Base_Color=(.42,.13,.11),Roughness=.28,Subsurface_Weight=.5,Subsurface_Scale=.002)
        for k,m in(("teeth",tm),("gums",gm)): u=b[k+"_u"]; o=mesh(k,s.V[u]/1000,b[k+"_f"],m,sub=1); s.TT.append((o,u))
    def pose(s,cof,look=(0.,0.),extra=None):
        V=s.V.copy(); 
        for k,v in cof.items():
            if abs(v)>1e-4: V+=s.E[s.J[k]]*v
        gx,gz=[math.radians(a) for a in look]
        for b in s.ball:          # the lids slide over the ball and the bulge of the cornea
            d=V-b[:3]; r=np.linalg.norm(d,axis=1); near=(r<b[3]+4)&(r>b[3]-7)&(d[:,1]<2); g=np.array([math.sin(gx)*math.cos(gz),-math.cos(gx)*math.cos(gz),math.sin(gz)]); u=np.arccos(np.clip((d/np.maximum(r,1e-6)[:,None])@g,-1,1))/(math.asin(b[4]/b[3])*1.3); lim=b[3]+.28+.95*np.clip(1-u*u,0,1); k=near&(r<lim+.8); nr=lim+.8*np.exp(np.minimum((r-lim-.8)/.8,0)); V[k]=b[:3]+d[k]/r[k][:,None]*nr[k][:,None]
        X=s.surf(V,extra); DV=V-s.V; put(s.o,X/1000); s.Vp=V
        for j,(o,cn,P,b) in enumerate(s.EY):
            sg=np.sign(b[0]); a=gx-sg*math.radians(.6); R=np.array([[math.cos(a),-math.sin(a),0],[math.sin(a),math.cos(a),0],[0,0,1]])@np.array([[1,0,0],[0,math.cos(gz),math.sin(gz)],[0,-math.sin(gz),math.cos(gz)]]); M=np.eye(4); M[:3,:3]=R; M[:3,3]=b[:3]/1000; o["M"]=M.ravel().tolist(); cn["M"]=M.ravel().tolist(); up=s.h["up"][j].astype(float); I,W=s.__dict__.setdefault("ub%d"%j,s.bind(up) if "ub%d"%j not in s.__dict__ else None); u2=up+(DV[I]*W[...,None]).sum(1); w=P@R.T+b[:3]; q=np.argsort(u2[:,0]); o.data.attributes["lid"].data.foreach_set("value",(np.interp(w[:,0],u2[q,0],u2[q,2])-w[:,2]).astype(np.float32)); o.data.update_tag()
        for o,X_,(I,W),up,j in s.LA:
            dv=(DV[I]*W[...,None]).sum(1); b=s.ball[j]; R0=X_[:,0]; R1=R0+dv; a0=np.arctan2(R0[:,2]-b[2],-(R0[:,1]-b[1])); a1=np.arctan2(R1[:,2]-b[2],-(R1[:,1]-b[1])); th=(a1-a0)*(.9 if up else .6); q=X_-R0[:,None]; ct,st=np.cos(th)[:,None],np.sin(th)[:,None]; Y=np.stack([q[...,0],q[...,1]*ct+q[...,2]*st,q[...,2]*ct-q[...,1]*st],-1); put(o,(R1[:,None]+Y)/1000)
        o,X_,(I,W)=s.BR; put(o,(X_+(DV[I]*W[...,None]).sum(1)[:,None])/1000)
        for o,u in s.TT: put(o,V[u]/1000)
        for o,P,r,(I,W) in s.TL: dv=(DV[I]*W[...,None]).sum(1); put(o,(tube(P+dv,r,8)/1000).reshape(-1,3) if r is not None else (P+dv[0])/1000)
        s.frame(getattr(s,"Mx",np.eye(4)))
    def objs(s): return [s.o]+[o for e in s.EY for o in e[:2]]+[l[0] for l in s.LA]+[s.BR[0]]+[t[0] for t in s.TT]+[t[0] for t in s.TL]
    def frame(s,M):
        s.Mx=np.asarray(M,float)
        for o in s.objs(): o.matrix_world=Matrix((s.Mx@np.array(o["M"]).reshape(4,4) if "M" in o else s.Mx).tolist())
